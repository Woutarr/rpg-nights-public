"""Horizon, occurrence restore, resource blocks, and player visibility."""
from datetime import datetime, time, timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from zoneinfo import ZoneInfo

from app.domain.night.entity import NightOccurrence, NightSeries, NightTable
from app.domain.night.schemas import NightResourceBlockCreate, NightSeriesCreate, NightTableCreate
from app.domain.shared.entity import (
    NightBookingStatus,
    NightCancelCause,
    NightOccurrencePlayerVisibility,
    NightOccurrenceStatus,
    NightSeriesFrequency,
    NightTableStatus,
)
from app.services.night.resource_block_service import NightResourceBlockService
from app.services.night_service import NightService
from tests.api.v1.test_night import _as_gm, _member_viewer


@pytest.mark.asyncio
async def test_series_horizon_opens_four_weekly_dates(
    db_session: AsyncSession, night_venue: dict
):
    service = NightService(db_session)
    wednesday = datetime(2026, 12, 2, 12, 0, tzinfo=ZoneInfo("Europe/Amsterdam"))
    series = await service.create_series(
        NightSeriesCreate(
            organization_id=UUID(night_venue["organization_id"]),
            name="Four weeks",
            local_start_time=time(19, 0),
            local_end_time=time(23, 0),
            frequency=NightSeriesFrequency.WEEKLY,
            weekday=2,
            visible_occurrence_count=4,
        )
    )
    await service.materialize_open_occurrences(
        series.id, now_utc=wednesday.astimezone(ZoneInfo("UTC"))
    )
    stored = await db_session.execute(
        select(NightOccurrence).where(NightOccurrence.series_id == series.id)
    )
    assert len(list(stored.scalars().all())) == 4


@pytest.mark.asyncio
async def test_admin_planning_sees_four_with_one_bookable_when_horizon_one(
    db_session: AsyncSession, night_venue: dict
):
    service = NightService(db_session)
    wednesday = datetime(2026, 12, 2, 12, 0, tzinfo=ZoneInfo("Europe/Amsterdam"))
    now_utc = wednesday.astimezone(ZoneInfo("UTC"))
    series = await service.create_series(
        NightSeriesCreate(
            organization_id=UUID(night_venue["organization_id"]),
            name="One open",
            local_start_time=time(19, 0),
            local_end_time=time(23, 0),
            frequency=NightSeriesFrequency.WEEKLY,
            weekday=2,
            visible_occurrence_count=1,
        )
    )
    admin_rows = await service.list_series_occurrences_admin(series.id, now_utc=now_utc)
    assert len(admin_rows) == 4
    assert sum(1 for _, bookable in admin_rows if bookable) == 1
    viewer = await _member_viewer(db_session, night_venue["organization_id"])
    open_list = await service.list_open_occurrences(
        UUID(night_venue["organization_id"]), viewer=viewer, now_utc=now_utc
    )
    assert len(open_list) == 1


@pytest.mark.asyncio
async def test_force_open_includes_later_date(
    db_session: AsyncSession, night_venue: dict
):
    service = NightService(db_session)
    wednesday = datetime(2026, 12, 2, 12, 0, tzinfo=ZoneInfo("Europe/Amsterdam"))
    now_utc = wednesday.astimezone(ZoneInfo("UTC"))
    series = await service.create_series(
        NightSeriesCreate(
            organization_id=UUID(night_venue["organization_id"]),
            name="One auto",
            local_start_time=time(19, 0),
            local_end_time=time(23, 0),
            frequency=NightSeriesFrequency.WEEKLY,
            weekday=2,
            visible_occurrence_count=1,
        )
    )
    admin_rows = await service.list_series_occurrences_admin(series.id, now_utc=now_utc)
    assert len(admin_rows) == 4
    second_occ = admin_rows[1][0]
    await service.set_occurrence_player_visibility(
        second_occ.id, NightOccurrencePlayerVisibility.OPEN.value
    )
    viewer = await _member_viewer(db_session, night_venue["organization_id"])
    open_list = await service.list_open_occurrences(
        UUID(night_venue["organization_id"]), viewer=viewer, now_utc=now_utc
    )
    assert len(open_list) == 2


@pytest.mark.asyncio
async def test_force_hide_removes_date_without_cancelling_tables(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    service = NightService(db_session)
    occ_id = UUID(night_stack["occurrence_id"])
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occ_id,
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Test",
            title="Still there",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    await service.set_occurrence_player_visibility(
        occ_id, NightOccurrencePlayerVisibility.HIDDEN.value
    )
    viewer = await _member_viewer(db_session, night_stack["organization_id"])
    open_list = await service.list_open_occurrences(
        UUID(night_stack["organization_id"]), viewer=viewer, now_utc=now_utc
    )
    assert not any(o.id == occ_id for o in open_list)
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.PUBLISHED.value


@pytest.mark.asyncio
async def test_restore_occurrence_after_cancel(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    admin_client: AsyncClient,
):
    service = NightService(db_session)
    occ_id = UUID(night_stack["occurrence_id"])
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occ_id,
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Test",
            title="Restore me",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    cancel = await admin_client.post(f"/api/v1/nights/occurrences/{occ_id}/cancel")
    assert cancel.status_code == 200
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.CANCELLED.value
    restore = await admin_client.post(f"/api/v1/nights/occurrences/{occ_id}/restore")
    assert restore.status_code == 200
    await db_session.refresh(refreshed)
    assert refreshed.status == NightTableStatus.PUBLISHED.value
    assert refreshed.cancel_cause is None


@pytest.mark.asyncio
async def test_resource_block_cancels_table(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    service = NightService(db_session)
    block_svc = NightResourceBlockService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Test",
            title="Blocked",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    block, cancelled = await block_svc.create_block(
        NightResourceBlockCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
        )
    )
    assert cancelled == 1
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.CANCELLED.value
    assert refreshed.cancel_cause == NightCancelCause.RESOURCE_BLOCK.value
    result = await block_svc.delete_block(block.id)
    assert result["tables_restored"] == 1
    await db_session.refresh(refreshed)
    assert refreshed.status == NightTableStatus.PUBLISHED.value
    assert refreshed.cancel_cause is None


@pytest.mark.asyncio
async def test_blocked_resource_ids_expand_venue_block(night_stack: dict, db_session: AsyncSession):
    block_svc = NightResourceBlockService(db_session)
    await block_svc.create_block(
        NightResourceBlockCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            venue_id=UUID(night_stack["venue_id"]),
        )
    )
    venue_ids, room_ids, room_table_ids = await block_svc.blocked_resource_ids(
        UUID(night_stack["occurrence_id"])
    )
    assert UUID(night_stack["venue_id"]) in venue_ids
    assert UUID(night_stack["room_id"]) in room_ids
    assert UUID(night_stack["room_table_id"]) in room_table_ids


@pytest.mark.asyncio
async def test_blocked_resource_ids_expand_room_block(night_stack: dict, db_session: AsyncSession):
    block_svc = NightResourceBlockService(db_session)
    await block_svc.create_block(
        NightResourceBlockCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_id=UUID(night_stack["room_id"]),
        )
    )
    venue_ids, room_ids, room_table_ids = await block_svc.blocked_resource_ids(
        UUID(night_stack["occurrence_id"])
    )
    assert venue_ids == set()
    assert UUID(night_stack["room_id"]) in room_ids
    assert UUID(night_stack["room_table_id"]) in room_table_ids


@pytest.mark.asyncio
async def test_blocked_resource_ids_table_block_only(night_stack: dict, db_session: AsyncSession):
    block_svc = NightResourceBlockService(db_session)
    await block_svc.create_block(
        NightResourceBlockCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
        )
    )
    venue_ids, room_ids, room_table_ids = await block_svc.blocked_resource_ids(
        UUID(night_stack["occurrence_id"])
    )
    assert venue_ids == set()
    assert room_ids == set()
    assert room_table_ids == {UUID(night_stack["room_table_id"])}


@pytest.mark.asyncio
async def test_blocked_resources_endpoint(
    night_stack: dict,
    db_session: AsyncSession,
    client: AsyncClient,
):
    block_svc = NightResourceBlockService(db_session)
    await block_svc.create_block(
        NightResourceBlockCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_id=UUID(night_stack["room_id"]),
        )
    )
    res = await client.get(
        f"/api/v1/nights/occurrences/{night_stack['occurrence_id']}/blocked-resources"
    )
    assert res.status_code == 200
    body = res.json()
    assert night_stack["room_id"] in body["room_ids"]
    assert night_stack["room_table_id"] in body["room_table_ids"]
    assert body["venue_ids"] == []


@pytest.mark.asyncio
async def test_reopen_venue_block_restores_bookings(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    from app.domain.user.entity import User

    service = NightService(db_session)
    block_svc = NightResourceBlockService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Test",
            title="Venue close",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)
    block, _ = await block_svc.create_block(
        NightResourceBlockCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            venue_id=UUID(night_stack["venue_id"]),
        )
    )
    await db_session.refresh(booking)
    assert booking.status == NightBookingStatus.CANCELLED.value
    result = await block_svc.delete_block(block.id)
    assert result["restored_booking_count"] == 1
    await db_session.refresh(booking)
    assert booking.status == NightBookingStatus.CONFIRMED.value
    assert booking.cancel_cause is None