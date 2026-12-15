"""Series schedule overlap detection and spot-closure resolution."""
from datetime import time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightSeries, NightTable
from app.domain.night.schemas import (
    NightSeriesCreate,
    NightSeriesUpdate,
    NightTableCreate,
    SeriesOverlapResolution,
)
from app.domain.shared.entity import NightOccurrenceStatus, NightSeriesFrequency
from app.services.night_service import NightService
from tests.api.v1.test_night import _as_gm


def _weekly_series_create(
    org_id: str,
    *,
    name: str = "Series B",
    weekday: int = 2,
    room_table_ids=None,
    local_start_time=time(19, 0),
    local_end_time=time(23, 0),
    overlap_resolution=None,
) -> NightSeriesCreate:
    return NightSeriesCreate(
        organization_id=UUID(org_id),
        name=name,
        local_start_time=local_start_time,
        local_end_time=local_end_time,
        frequency=NightSeriesFrequency.WEEKLY,
        weekday=weekday,
        room_table_ids=room_table_ids,
        overlap_resolution=overlap_resolution,
    )


@pytest.mark.asyncio
async def test_create_series_rejects_overlapping_table_same_time(
    db_session: AsyncSession, night_stack: dict
):
    service = NightService(db_session)
    org_id = night_stack["organization_id"]
    table_id = UUID(night_stack["room_table_id"])
    with pytest.raises(HTTPException) as exc:
        await service.create_series(
            _weekly_series_create(
                org_id,
                name="Overlap",
                room_table_ids=[table_id],
            )
        )
    assert exc.value.status_code == 409
    assert "conflicts" in exc.value.detail


@pytest.mark.asyncio
async def test_create_series_allows_same_table_different_weekday(
    db_session: AsyncSession, night_stack: dict
):
    service = NightService(db_session)
    org_id = night_stack["organization_id"]
    table_id = UUID(night_stack["room_table_id"])
    created = await service.create_series(
        _weekly_series_create(
            org_id,
            name="Thursday",
            weekday=3,
            room_table_ids=[table_id],
        )
    )
    assert created.id is not None


@pytest.mark.asyncio
async def test_create_series_allows_touching_end_and_start(
    db_session: AsyncSession, night_stack: dict
):
    service = NightService(db_session)
    org_id = night_stack["organization_id"]
    table_id = UUID(night_stack["room_table_id"])
    created = await service.create_series(
        _weekly_series_create(
            org_id,
            name="Late",
            local_start_time=time(23, 0),
            local_end_time=time(23, 30),
            room_table_ids=[table_id],
        )
    )
    assert created.id is not None


@pytest.mark.asyncio
async def test_close_other_cancels_existing_series_table(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    org_id = night_stack["organization_id"]
    table_id = UUID(night_stack["room_table_id"])
    gm = await _as_gm(db_session, test_user["id"], org_id)
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=table_id,
            game_system_name="D&D",
            title="Existing",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    existing_series = await db_session.get(NightSeries, UUID(night_stack["series_id"]))
    assert existing_series is not None

    second = await service.create_series(
        _weekly_series_create(
            org_id,
            name="Overlap resolved",
            room_table_ids=[table_id],
            overlap_resolution=SeriesOverlapResolution(
                action="close_other",
                other_series_id=existing_series.id,
            ),
        )
    )
    assert second.id is not None
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed is not None
    assert refreshed.status == "CANCELLED"


@pytest.mark.asyncio
async def test_all_venues_series_clashes_with_restricted_series(
    db_session: AsyncSession, night_stack: dict
):
    service = NightService(db_session)
    org_id = night_stack["organization_id"]
    table_id = UUID(night_stack["room_table_id"])
    await service.update_series(
        UUID(night_stack["series_id"]),
        NightSeriesUpdate(room_table_ids=[table_id]),
    )
    with pytest.raises(HTTPException) as exc:
        await service.create_series(
            _weekly_series_create(org_id, name="All venues", room_table_ids=None)
        )
    assert exc.value.status_code == 409