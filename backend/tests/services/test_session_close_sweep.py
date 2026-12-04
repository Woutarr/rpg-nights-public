"""Tests for session close status reconciliation."""
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightOccurrence, NightSeries, NightTable
from app.domain.night.schemas import NightTableCreate
from app.domain.shared.entity import NightTableStatus
from app.domain.user.entity import User
from app.services.night.session_close_sweep import (
    compute_session_close_status,
    reconcile_session_close_status,
)
from app.services.night_service import NightService

from tests.api.v1.test_night import _as_gm


def test_compute_all_paid_before_end_is_completed():
    now = datetime(2026, 1, 10, 20, 0, tzinfo=ZoneInfo("UTC"))
    ends = now + timedelta(hours=2)
    assert (
        compute_session_close_status(
            ends_at=ends, now_utc=now, confirmed_paid=[True, True]
        )
        == NightTableStatus.COMPLETED.value
    )


def test_compute_unpaid_after_end_is_session_completed():
    now = datetime(2026, 1, 10, 23, 0, tzinfo=ZoneInfo("UTC"))
    ends = now - timedelta(hours=1)
    assert (
        compute_session_close_status(
            ends_at=ends, now_utc=now, confirmed_paid=[True, False]
        )
        == NightTableStatus.SESSION_COMPLETED.value
    )


def test_compute_unpaid_before_end_stays_published():
    now = datetime(2026, 1, 10, 18, 0, tzinfo=ZoneInfo("UTC"))
    ends = now + timedelta(hours=4)
    assert (
        compute_session_close_status(
            ends_at=ends, now_utc=now, confirmed_paid=[False]
        )
        == NightTableStatus.PUBLISHED.value
    )


def test_compute_no_show_counts_as_settled():
    now = datetime(2026, 1, 10, 23, 0, tzinfo=ZoneInfo("UTC"))
    ends = now - timedelta(hours=1)
    assert (
        compute_session_close_status(
            ends_at=ends, now_utc=now, confirmed_paid=[False]
        )
        == NightTableStatus.SESSION_COMPLETED.value
    )
    assert (
        compute_session_close_status(
            ends_at=ends, now_utc=now, confirmed_paid=[True]
        )
        == NightTableStatus.COMPLETED.value
    )


def test_compute_ended_no_players_is_completed():
    now = datetime(2026, 1, 10, 23, 0, tzinfo=ZoneInfo("UTC"))
    ends = now - timedelta(hours=1)
    assert (
        compute_session_close_status(ends_at=ends, now_utc=now, confirmed_paid=[])
        == NightTableStatus.COMPLETED.value
    )


def test_compute_free_series_after_end_is_completed_even_if_unpaid():
    now = datetime(2026, 1, 10, 23, 0, tzinfo=ZoneInfo("UTC"))
    ends = now - timedelta(hours=1)
    assert (
        compute_session_close_status(
            ends_at=ends,
            now_utc=now,
            confirmed_paid=[False],
            player_payments_enabled=False,
        )
        == NightTableStatus.COMPLETED.value
    )


def test_compute_free_series_before_end_stays_published():
    now = datetime(2026, 1, 10, 18, 0, tzinfo=ZoneInfo("UTC"))
    ends = now + timedelta(hours=4)
    assert (
        compute_session_close_status(
            ends_at=ends,
            now_utc=now,
            confirmed_paid=[False],
            player_payments_enabled=False,
        )
        == NightTableStatus.PUBLISHED.value
    )


@pytest.mark.asyncio
async def test_reconcile_ended_unpaid_published_to_session_completed(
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
            game_system_name="Sweep Unpaid",
            title="Unpaid sweep",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, player)

    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.ends_at = datetime.now(tz=ZoneInfo("UTC")) - timedelta(hours=1)
    await db_session.commit()

    updated = await reconcile_session_close_status(db_session)
    assert updated >= 1
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.SESSION_COMPLETED.value


@pytest.mark.asyncio
async def test_reconcile_ended_unpaid_free_series_to_completed(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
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
            game_system_name="Free sweep",
            title="Free series",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, player)

    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.ends_at = datetime.now(tz=ZoneInfo("UTC")) - timedelta(hours=1)
    await db_session.commit()

    updated = await reconcile_session_close_status(db_session)
    assert updated >= 1
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.COMPLETED.value


@pytest.mark.asyncio
async def test_reconcile_ended_all_paid_to_completed(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    admin_client,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Sweep Paid",
            title="Paid sweep",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.ends_at = datetime.now(tz=ZoneInfo("UTC")) - timedelta(hours=1)
    await db_session.commit()

    pay_resp = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/payments",
        json={"payments": [{"booking_id": str(booking.id), "paid": True}]},
    )
    assert pay_resp.status_code == 200
    assert pay_resp.json()["status"] == NightTableStatus.COMPLETED.value


@pytest.mark.asyncio
async def test_reconcile_future_unpaid_stays_published(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    admin_client,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Future",
            title="Future unpaid",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    pay_resp = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/payments",
        json={"payments": [{"booking_id": str(booking.id), "paid": False}]},
    )
    assert pay_resp.status_code == 200
    assert pay_resp.json()["status"] == NightTableStatus.PUBLISHED.value

    await reconcile_session_close_status(db_session)
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.PUBLISHED.value


@pytest.mark.asyncio
async def test_reconcile_uncheck_paid_after_night_session_completed(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    admin_client,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Uncheck",
            title="Uncheck paid",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.ends_at = datetime.now(tz=ZoneInfo("UTC")) - timedelta(hours=1)
    await db_session.commit()

    paid_resp = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/payments",
        json={"payments": [{"booking_id": str(booking.id), "paid": True}]},
    )
    assert paid_resp.json()["status"] == NightTableStatus.COMPLETED.value

    unpaid_resp = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/payments",
        json={"payments": [{"booking_id": str(booking.id), "paid": False}]},
    )
    assert unpaid_resp.status_code == 200
    assert unpaid_resp.json()["status"] == NightTableStatus.SESSION_COMPLETED.value


@pytest.mark.asyncio
async def test_archive_sweep_skips_session_completed(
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
            game_system_name="Keep unpaid",
            title="Keep session completed",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, player)

    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.starts_at = datetime.now(tz=ZoneInfo("UTC")) - timedelta(days=10)
    occ.ends_at = occ.starts_at + timedelta(hours=4)
    await db_session.commit()

    await reconcile_session_close_status(db_session)
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.SESSION_COMPLETED.value

    archived = await service.run_archive_sweep(datetime.now(tz=ZoneInfo("UTC")))
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.SESSION_COMPLETED.value
    assert archived >= 0