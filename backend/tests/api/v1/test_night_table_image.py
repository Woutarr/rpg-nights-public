"""Per-table session cover image API."""
import base64
from datetime import timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.media.entity import Media
from app.domain.night.schemas import NightTableCreate
from app.services.night.night_table_image_cleanup import purge_expired_night_table_uploads
from app.services.night_service import NightService

from tests.api.v1.test_night import _as_gm

MINI_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture
def media_root(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", str(tmp_path))
    return tmp_path


@pytest.mark.asyncio
async def test_host_upload_cover_precedence(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="With cover",
            language="en",
            max_players=5,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    headers = {"X-User-ID": test_user["id"]}
    patch = await client.patch(
        f"/api/v1/nights/tables/{table.id}/image-url",
        json={"image_url": "https://example.com/custom.png"},
        headers=headers,
    )
    assert patch.status_code == 200
    data = patch.json()
    assert data["cover_image_url"] == "https://example.com/custom.png"
    assert data["table_image_url"] == "https://example.com/custom.png"

    got = await client.get(f"/api/v1/nights/tables/{table.id}", headers=headers)
    assert got.json()["cover_image_url"] == "https://example.com/custom.png"


@pytest.mark.asyncio
async def test_non_host_cannot_set_cover(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    media_root,
):
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Locked cover",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    resp = await client.post(
        f"/api/v1/nights/tables/{table.id}/image",
        headers={"X-User-ID": second_test_user["id"]},
        files={"file": ("cover.png", MINI_PNG, "image/png")},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_cancel_removes_uploaded_cover(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    from app.domain.night.entity import NightTable

    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Blades",
            title="Cancel cover",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    from app.services.night_table_image_service import NightTableImageService

    img = NightTableImageService(db_session)
    table = await img.set_image(table, gm.id, MINI_PNG, "cover.png", "image/png")
    await db_session.commit()
    assert table.image_media_id is not None

    await service.cancel_table(table.id, gm)
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.image_media_id is None
    media = await db_session.execute(select(Media).where(Media.entity_id == table.id))
    assert media.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_purge_after_occurrence_ends(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    media_root,
):
    from app.domain.night.entity import NightOccurrence, NightTable

    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Cyberpunk",
            title="Ended night",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    from app.services.night_table_image_service import NightTableImageService

    img = NightTableImageService(db_session)
    await img.set_image(table, gm.id, MINI_PNG, "cover.png", "image/png")
    await db_session.commit()

    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.ends_at = now_utc - timedelta(hours=1)
    await db_session.commit()

    purged = await purge_expired_night_table_uploads(
        db_session, now_utc=now_utc, commit=True
    )
    assert purged == 1
    row = await db_session.get(NightTable, table.id)
    assert row.image_media_id is None