"""Avatars, age bands, venue caps, co-GMs, and discussions."""
from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.schemas import NightTableCreate
from app.domain.user.entity import User
from app.services.night_service import NightService
from tests.api.v1.test_night import _as_gm


@pytest.mark.asyncio
async def test_booking_rejects_over_max_age(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    player = await db_session.get(User, UUID(test_user["id"]))
    player.birth_date = date(1980, 1, 1)
    await db_session.commit()
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Kids",
            title="Young",
            language="en",
            max_age=12,
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    with pytest.raises(Exception) as exc:
        await service.book_table(table.id, player)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_session_max_players_capped_by_venue_table(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    from app.domain.night.entity import RoomTable

    rt = await db_session.get(RoomTable, UUID(night_stack["room_table_id"]))
    rt.max_players = 4
    await db_session.commit()
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    with pytest.raises(Exception) as exc:
        await service.suggest_table(
            NightTableCreate(
                occurrence_id=UUID(night_stack["occurrence_id"]),
                room_table_id=UUID(night_stack["room_table_id"]),
                game_system_name="Big",
                title="Too many",
                language="en",
                max_players=8,
                publish=True,
            ),
            gm,
            now_utc=now_utc,
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_discussion_requires_confirmed_player(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Talk",
            title="Chat",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    book = await client.post(
        f"/api/v1/nights/tables/{table.id}/bookings",
        headers={"X-User-ID": test_user["id"]},
    )
    assert book.status_code == 201
    allowed = await client.get(
        f"/api/v1/nights/tables/{table.id}/discussion",
        headers={"X-User-ID": test_user["id"]},
    )
    assert allowed.status_code == 200
    deny = await client.get(
        f"/api/v1/nights/tables/{table.id}/discussion",
        headers={"X-User-ID": second_test_user["id"]},
    )
    assert deny.status_code == 403