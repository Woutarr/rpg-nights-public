"""Shared helpers for organisation message digest builders."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import List, Optional, Tuple
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.messaging.enums import MessageChannel, MessageType
from app.domain.night.entity import (
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.shared.entity import (
    NightBookingStatus,
    NightOccurrenceStatus,
    NightTableStatus,
)
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.digest_types import DigestTableRow, DigestVenueGroup


async def resolve_target_date(
    db: AsyncSession,
    organization_id: UUID,
    tz_name: str,
    now_utc: datetime,
) -> Optional[datetime.date]:
    """Next org-local date with a scheduled night whose earliest occurrence has not started."""
    stmt = (
        select(NightOccurrence.starts_at)
        .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
        .where(
            NightSeries.organization_id == organization_id,
            NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
            NightOccurrence.ends_at > now_utc,
        )
        .order_by(NightOccurrence.starts_at.asc())
    )
    result = await db.execute(stmt)
    starts_list = list(result.scalars().all())
    if not starts_list:
        return None

    tz = ZoneInfo(tz_name)
    by_date: dict = {}
    for starts_at in starts_list:
        local_date = starts_at.astimezone(tz).date()
        by_date.setdefault(local_date, []).append(starts_at)

    for local_date in sorted(by_date.keys()):
        earliest = min(by_date[local_date])
        if earliest > now_utc:
            return local_date
    return None


async def resolve_message_window(
    repo: MessagingRepository,
    organization_id: UUID,
    message_type: MessageType,
    now_utc: datetime,
    tz_name: str,
    schedule_send_time: time,
) -> Tuple[datetime, datetime, datetime.date]:
    """Return window_start, window_end, run_local_date for the current send cycle."""
    tz = ZoneInfo(tz_name)
    now_local = now_utc.astimezone(tz)
    run_local_date = now_local.date()

    latest = await repo.get_latest_run(
        organization_id,
        message_type,
        channel=MessageChannel.INTERNAL,
    )
    if latest:
        window_start = latest.window_end
    else:
        window_start = datetime.combine(
            run_local_date - timedelta(days=3650),
            time.min,
            tzinfo=ZoneInfo("UTC"),
        )

    window_end = now_utc
    return window_start, window_end, run_local_date


async def org_has_night_on_local_date(
    db: AsyncSession,
    organization_id: UUID,
    tz_name: str,
    local_date,
    now_utc: datetime,
) -> bool:
    tz = ZoneInfo(tz_name)
    day_start = datetime.combine(local_date, time.min, tzinfo=tz)
    day_end = datetime.combine(local_date, time.max, tzinfo=tz)
    stmt = (
        select(NightOccurrence.id)
        .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
        .where(
            NightSeries.organization_id == organization_id,
            NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
            NightOccurrence.starts_at >= day_start.astimezone(ZoneInfo("UTC")),
            NightOccurrence.starts_at <= day_end.astimezone(ZoneInfo("UTC")),
            NightOccurrence.ends_at > now_utc,
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None


def format_local_start(starts_at: datetime, tz_name: str) -> str:
    tz = ZoneInfo(tz_name)
    local = starts_at.astimezone(tz)
    return local.strftime("%H:%M")


async def fetch_tables_with_seats(
    db: AsyncSession,
    organization_id: UUID,
    tz_name: str,
    *,
    occurrence_filter,
    extra_table_where,
) -> List[tuple]:
    confirmed_subq = (
        select(
            NightBooking.night_table_id.label("table_id"),
            func.count(NightBooking.id).label("confirmed_count"),
        )
        .where(NightBooking.status == NightBookingStatus.CONFIRMED.value)
        .group_by(NightBooking.night_table_id)
        .subquery()
    )
    stmt = (
        select(
            NightTable,
            NightOccurrence,
            Venue,
            Room,
            RoomTable,
            func.coalesce(confirmed_subq.c.confirmed_count, 0).label(
                "confirmed_count"
            ),
        )
        .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
        .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
        .join(RoomTable, NightTable.room_table_id == RoomTable.id)
        .join(Room, RoomTable.room_id == Room.id)
        .join(Venue, Room.venue_id == Venue.id)
        .outerjoin(confirmed_subq, NightTable.id == confirmed_subq.c.table_id)
        .where(
            NightSeries.organization_id == organization_id,
            NightTable.status == NightTableStatus.PUBLISHED.value,
            NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
            NightTable.max_players.isnot(None),
            *extra_table_where,
        )
        .where(occurrence_filter)
        .options(selectinload(NightTable.occurrence))
        .order_by(NightOccurrence.starts_at, Venue.name, Room.name, RoomTable.label)
    )
    result = await db.execute(stmt)
    return list(result.all())


def rows_to_venue_groups(
    rows: List[tuple],
    tz_name: str,
    *,
    date_filter=None,
) -> List[DigestVenueGroup]:
    tz = ZoneInfo(tz_name)
    venue_map: dict[UUID, DigestVenueGroup] = {}
    for table, occ, venue, room, room_table, confirmed_count in rows:
        local_date = occ.starts_at.astimezone(tz).date()
        if date_filter is not None and local_date != date_filter:
            continue
        is_full = confirmed_count >= table.max_players
        row = DigestTableRow(
            table_id=table.id,
            title=table.title,
            confirmed_count=int(confirmed_count),
            max_players=int(table.max_players),
            venue_id=venue.id,
            venue_name=venue.name,
            room_name=room.name,
            table_label=room_table.label,
            night_date=local_date,
            starts_at_local=format_local_start(occ.starts_at, tz_name),
            is_full=is_full,
        )
        group = venue_map.get(venue.id)
        if not group:
            group = DigestVenueGroup(
                venue_id=venue.id, venue_name=venue.name, tables=[]
            )
            venue_map[venue.id] = group
        group.tables.append(row)
    return list(venue_map.values())