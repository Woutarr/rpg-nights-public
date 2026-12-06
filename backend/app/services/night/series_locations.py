"""Series-scoped physical table allow-lists."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightSeries, NightSeriesRoomTable, Room, RoomTable, Venue


async def list_series_room_table_ids(
    db: AsyncSession, series_id: UUID
) -> list[UUID]:
    result = await db.execute(
        select(NightSeriesRoomTable.room_table_id).where(
            NightSeriesRoomTable.series_id == series_id
        )
    )
    return list(result.scalars().all())


async def batch_series_room_table_ids(
    db: AsyncSession, series_ids: set[UUID]
) -> dict[UUID, list[UUID]]:
    if not series_ids:
        return {}
    result = await db.execute(
        select(
            NightSeriesRoomTable.series_id,
            NightSeriesRoomTable.room_table_id,
        ).where(NightSeriesRoomTable.series_id.in_(series_ids))
    )
    out: dict[UUID, list[UUID]] = {sid: [] for sid in series_ids}
    for series_id, room_table_id in result.all():
        out[series_id].append(room_table_id)
    return out


async def assert_room_tables_belong_to_org(
    db: AsyncSession,
    organization_id: UUID,
    room_table_ids: list[UUID],
) -> None:
    if not room_table_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one table or use all venues",
        )
    result = await db.execute(
        select(RoomTable.id)
        .join(Room, RoomTable.room_id == Room.id)
        .join(Venue, Room.venue_id == Venue.id)
        .where(
            RoomTable.id.in_(room_table_ids),
            Venue.organization_id == organization_id,
        )
    )
    found = set(result.scalars().all())
    missing = set(room_table_ids) - found
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more tables belong to another organisation",
        )


async def apply_series_room_tables(
    db: AsyncSession,
    series: NightSeries,
    room_table_ids: Optional[list[UUID]],
) -> None:
    """None clears restriction (all venues). Non-empty list snapshots allowed tables."""
    if room_table_ids is None:
        series.locations_restricted = False
        await db.execute(
            delete(NightSeriesRoomTable).where(
                NightSeriesRoomTable.series_id == series.id
            )
        )
        return
    if not room_table_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one table or use all venues",
        )
    unique_ids = list(dict.fromkeys(room_table_ids))
    await assert_room_tables_belong_to_org(db, series.organization_id, unique_ids)
    series.locations_restricted = True
    await db.execute(
        delete(NightSeriesRoomTable).where(
            NightSeriesRoomTable.series_id == series.id
        )
    )
    for rt_id in unique_ids:
        db.add(
            NightSeriesRoomTable(series_id=series.id, room_table_id=rt_id)
        )


def allowed_ids_for_series(
    series: NightSeries,
    grants: dict[UUID, list[UUID]],
) -> Optional[list[UUID]]:
    if not series.locations_restricted:
        return None
    return grants.get(series.id, [])


async def assert_room_table_allowed_for_series(
    db: AsyncSession,
    series: NightSeries,
    room_table_id: UUID,
) -> None:
    if not series.locations_restricted:
        return
    ids = await list_series_room_table_ids(db, series.id)
    if room_table_id not in ids:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This table is not available for this series",
        )