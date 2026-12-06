"""Series age bounds and location grants when hosting sessions."""
from datetime import time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightSeries, NightSeriesRoomTable, RoomTable
from app.domain.night.schemas import NightSeriesUpdate, NightTableCreate
from app.services.night.age_policy import resolve_session_ages_for_series_copy
from app.services.night_service import NightService
from tests.api.v1.test_night import _as_gm


@pytest.mark.asyncio
async def test_create_table_requires_series_min_age(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.min_age = 16
    await db_session.commit()
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    with pytest.raises(Exception) as exc:
        await service.create_table(
            NightTableCreate(
                occurrence_id=UUID(night_stack["occurrence_id"]),
                room_table_id=UUID(night_stack["room_table_id"]),
                game_system_name="D&D",
                title="No age",
                language="en",
                max_players=4,
                publish=False,
            ),
            gm,
            now_utc=now_utc,
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_create_table_allows_stricter_than_series_floor(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.min_age = 12
    await db_session.commit()
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="Stricter",
            language="en",
            max_players=4,
            min_age=16,
            publish=False,
        ),
        gm,
        now_utc=now_utc,
    )
    assert table.min_age == 16


@pytest.mark.asyncio
async def test_publish_rejects_draft_missing_series_required_age(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.min_age = 18
    await db_session.commit()
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    draft = await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="Draft",
            language="en",
            max_players=4,
            min_age=18,
            publish=False,
        ),
        gm,
        now_utc=now_utc,
    )
    draft.min_age = None
    await db_session.commit()
    with pytest.raises(Exception) as exc:
        await service.publish_table(draft.id, gm, now_utc=now_utc)
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_restricted_series_rejects_other_room_table(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    other = RoomTable(id=uuid4(), room_id=UUID(night_stack["room_id"]), label="T2")
    db_session.add(other)
    await db_session.flush()
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    series.locations_restricted = True
    db_session.add(
        NightSeriesRoomTable(
            series_id=series.id, room_table_id=UUID(night_stack["room_table_id"])
        )
    )
    await db_session.commit()
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    with pytest.raises(Exception) as exc:
        await service.create_table(
            NightTableCreate(
                occurrence_id=UUID(night_stack["occurrence_id"]),
                room_table_id=other.id,
                game_system_name="D&D",
                title="Wrong table",
                language="en",
                max_players=4,
                publish=False,
            ),
            gm,
            now_utc=now_utc,
        )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_update_series_locations_snapshot(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    other = RoomTable(id=uuid4(), room_id=UUID(night_stack["room_id"]), label="T3")
    db_session.add(other)
    await db_session.commit()
    updated = await service.update_series(
        series.id,
        NightSeriesUpdate(room_table_ids=[UUID(night_stack["room_table_id"])]),
    )
    assert updated.locations_restricted is True
    read = await service.build_series_read(updated)
    assert read.room_table_ids == [UUID(night_stack["room_table_id"])]
    cleared = await service.update_series(series.id, NightSeriesUpdate(room_table_ids=None))
    assert cleared.locations_restricted is False
    read_cleared = await service.build_series_read(cleared)
    assert read_cleared.room_table_ids is None


def test_history_copy_clamps_ages_into_series_band():
    series = NightSeries(
        organization_id=uuid4(),
        name="Teens",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency="WEEKLY",
        min_age=14,
        max_age=17,
    )
    min_age, max_age = resolve_session_ages_for_series_copy(
        series, min_age=12, max_age=16
    )
    assert min_age == 14
    assert max_age == 16