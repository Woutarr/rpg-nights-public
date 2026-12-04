"""Series player_payments_enabled flag."""
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightSeries, NightTable
from app.domain.night.schemas import NightTableCreate
from app.domain.shared.entity import NightTableStatus
from app.domain.user.entity import User
from app.services.night.history import NightHistoryService
from app.services.night_service import NightService

from tests.api.v1.test_night import _as_gm
from tests.api.v1.test_payments_collector import _collector_user


@pytest.mark.asyncio
async def test_patch_series_player_payments_enabled(
    org_admin_client: AsyncClient,
    night_stack: dict,
):
    series_id = night_stack["series_id"]
    patch = await org_admin_client.patch(
        f"/api/v1/nights/series/{series_id}",
        json={"player_payments_enabled": False},
    )
    assert patch.status_code == 200
    assert patch.json()["player_payments_enabled"] is False

    get_list = await org_admin_client.get("/api/v1/nights/series")
    row = next(s for s in get_list.json() if s["id"] == series_id)
    assert row["player_payments_enabled"] is False


@pytest.mark.asyncio
async def test_collector_list_omits_free_series_table(
    db_session: AsyncSession,
    night_stack: dict,
    second_test_user: dict,
    client: AsyncClient,
):
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.player_payments_enabled = False
    await db_session.commit()

    service = NightService(db_session)
    gm = await _collector_user(
        db_session, night_stack["organization_id"], can_collect=True
    )
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Free",
            title="Free night",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, player)

    client.headers["X-User-ID"] = str(gm.id)
    resp = await client.get(
        "/api/v1/nights/payments",
        params={"organization_id": night_stack["organization_id"]},
    )
    assert resp.status_code == 200
    ids = {s["night_table_id"] for s in resp.json()["sessions"]}
    assert str(table.id) not in ids


@pytest.mark.asyncio
async def test_admin_payment_update_rejected_for_free_series(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    org_admin_client: AsyncClient,
):
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.player_payments_enabled = False
    await db_session.commit()

    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Free",
            title="No pay admin",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    resp = await org_admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/payments",
        json={"payments": [{"booking_id": str(booking.id), "paid": True}]},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_history_detail_omits_payment_fields_for_free_series(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    test_org_admin: dict,
):
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.player_payments_enabled = False
    await db_session.commit()

    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Free",
            title="History free",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, player)

    admin = await db_session.get(User, UUID(test_org_admin["id"]))
    hist = NightHistoryService(db_session)
    detail = await hist.get_detail(table.id, admin)
    assert detail.player_payments_enabled is False
    assert detail.confirmed_players[0].paid is None
    assert detail.confirmed_players[0].booking_id is None


@pytest.mark.asyncio
async def test_admin_unpaid_attention_excludes_free_series(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    test_org_admin: dict,
):
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.player_payments_enabled = False
    await db_session.commit()

    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Free",
            title="Unpaid filter",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, player)

    refreshed = await db_session.get(NightTable, table.id)
    refreshed.status = NightTableStatus.SESSION_COMPLETED.value
    await db_session.commit()

    admin = await db_session.get(User, UUID(test_org_admin["id"]))
    hist = NightHistoryService(db_session)
    items, total = await hist.list_admin(
        admin,
        organization_id=UUID(night_stack["organization_id"]),
        attention="unpaid",
    )
    assert total == 0
    assert all(i.id != table.id for i in items)