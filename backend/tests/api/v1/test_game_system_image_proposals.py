"""Host-suggested game system catalog images."""
import base64
from datetime import timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.night.entity import (
    GameSystem,
    GameSystemImageProposal,
    GameSystemImageProposalStatus,
    NightTable,
)
from app.domain.night.schemas import GameSystemMergeRequest, NightTableCreate
from app.services.night.game_system_normalize import normalize_game_system_name
from app.services.night_service import NightService

from tests.api.v1.test_night import _as_gm

MINI_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture
def media_root(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", str(tmp_path))
    return tmp_path


async def _table_without_catalog_image(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    *,
    game_system_name: str = "No Cover RPG",
) -> tuple[NightTable, GameSystem]:
    normalized = normalize_game_system_name(game_system_name)
    gs = GameSystem(
        id=uuid4(), name=game_system_name, normalized_name=normalized
    )
    db_session.add(gs)
    await db_session.commit()

    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name=game_system_name,
            title="Proposal host",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    await db_session.refresh(table)
    return table, gs


@pytest.mark.asyncio
async def test_suggest_external_url_creates_pending_proposal(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    table, gs = await _table_without_catalog_image(
        db_session, night_stack, test_user
    )
    headers = {"X-User-ID": test_user["id"]}
    patch = await client.patch(
        f"/api/v1/nights/tables/{table.id}/image-url",
        json={
            "image_url": "https://example.com/custom.png",
            "suggest_as_default": True,
        },
        headers=headers,
    )
    assert patch.status_code == 200
    assert patch.json()["table_image_url"] == "https://example.com/custom.png"

    rows = (
        await db_session.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.game_system_id == gs.id,
                GameSystemImageProposal.status
                == GameSystemImageProposalStatus.PENDING,
            )
        )
    ).scalars().all()
    assert len(rows) == 1
    assert rows[0].image_external_url == "https://example.com/custom.png"
    assert rows[0].night_table_id == table.id


@pytest.mark.asyncio
async def test_suggest_flag_noop_when_system_has_image(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    table, gs = await _table_without_catalog_image(
        db_session, night_stack, test_user
    )
    gs.image_external_url = "https://example.com/existing.png"
    await db_session.commit()
    headers = {"X-User-ID": test_user["id"]}
    patch = await client.patch(
        f"/api/v1/nights/tables/{table.id}/image-url",
        json={
            "image_url": "https://example.com/custom.png",
            "suggest_as_default": True,
        },
        headers=headers,
    )
    assert patch.status_code == 200
    count = (
        await db_session.execute(select(GameSystemImageProposal))
    ).scalars().all()
    assert count == []


@pytest.mark.asyncio
async def test_second_suggestion_replaces_first_for_same_user(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    table, gs = await _table_without_catalog_image(
        db_session, night_stack, test_user
    )
    headers = {"X-User-ID": test_user["id"]}
    await client.patch(
        f"/api/v1/nights/tables/{table.id}/image-url",
        json={
            "image_url": "https://example.com/first.png",
            "suggest_as_default": True,
        },
        headers=headers,
    )
    await client.patch(
        f"/api/v1/nights/tables/{table.id}/image-url",
        json={
            "image_url": "https://example.com/second.png",
            "suggest_as_default": True,
        },
        headers=headers,
    )
    rows = (
        await db_session.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.game_system_id == gs.id
            )
        )
    ).scalars().all()
    assert len(rows) == 1
    assert rows[0].image_external_url == "https://example.com/second.png"


@pytest.mark.asyncio
async def test_admin_accept_sets_catalog_image(
    admin_client: AsyncClient,
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    table, gs = await _table_without_catalog_image(
        db_session, night_stack, test_user, game_system_name="Accept Me RPG"
    )
    headers = {"X-User-ID": test_user["id"]}
    await client.patch(
        f"/api/v1/nights/tables/{table.id}/image-url",
        json={
            "image_url": "https://example.com/winner.png",
            "suggest_as_default": True,
        },
        headers=headers,
    )
    pending = (
        await db_session.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.game_system_id == gs.id
            )
        )
    ).scalar_one()

    accept = await admin_client.post(
        f"/api/v1/nights/game-systems/image-proposals/{pending.id}/accept"
    )
    assert accept.status_code == 200
    assert accept.json()["image_external_url"] == "https://example.com/winner.png"

    await db_session.refresh(gs)
    assert gs.image_external_url == "https://example.com/winner.png"
    await db_session.refresh(pending)
    assert pending.status == GameSystemImageProposalStatus.ACCEPTED


@pytest.mark.asyncio
async def test_org_admin_cannot_accept_proposal(
    org_admin_client: AsyncClient,
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    table, _gs = await _table_without_catalog_image(
        db_session, night_stack, test_user
    )
    await client.patch(
        f"/api/v1/nights/tables/{table.id}/image-url",
        json={
            "image_url": "https://example.com/x.png",
            "suggest_as_default": True,
        },
        headers={"X-User-ID": test_user["id"]},
    )
    proposal_id = (
        await db_session.execute(select(GameSystemImageProposal))
    ).scalar_one().id
    resp = await org_admin_client.post(
        f"/api/v1/nights/game-systems/image-proposals/{proposal_id}/accept"
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_upload_suggestion_copies_file(
    client: AsyncClient,
    admin_client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    table, gs = await _table_without_catalog_image(
        db_session, night_stack, test_user, game_system_name="Upload Suggest"
    )
    headers = {"X-User-ID": test_user["id"]}
    upload = await client.post(
        f"/api/v1/nights/tables/{table.id}/image",
        headers=headers,
        files={"file": ("cover.png", MINI_PNG, "image/png")},
        data={"suggest_as_default": "true"},
    )
    assert upload.status_code == 200
    proposal = (
        await db_session.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.game_system_id == gs.id
            )
        )
    ).scalar_one()
    assert proposal.image_media_id is not None

    accept = await admin_client.post(
        f"/api/v1/nights/game-systems/image-proposals/{proposal.id}/accept"
    )
    assert accept.status_code == 200
    assert accept.json()["image_url"]
    await db_session.refresh(table)
    assert table.image_media_id is not None


@pytest.mark.asyncio
async def test_merge_moves_proposals_when_target_has_no_image(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    service = NightService(db_session)
    table, source = await _table_without_catalog_image(
        db_session, night_stack, test_user, game_system_name="Src Merge Prop"
    )
    target = GameSystem(id=uuid4(), name="Tgt", normalized_name="tgt merge prop")
    db_session.add(target)
    await db_session.commit()

    proposal = GameSystemImageProposal(
        id=uuid4(),
        game_system_id=source.id,
        night_table_id=table.id,
        submitted_by_user_id=UUID(test_user["id"]),
        image_external_url="https://example.com/prop.png",
        status=GameSystemImageProposalStatus.PENDING,
    )
    db_session.add(proposal)
    await db_session.commit()

    await service.merge_game_systems(
        GameSystemMergeRequest(source_id=source.id, target_id=target.id)
    )
    moved = (
        await db_session.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.game_system_id == target.id
            )
        )
    ).scalar_one()
    assert moved.image_external_url == "https://example.com/prop.png"