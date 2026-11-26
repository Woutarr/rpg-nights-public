"""Build open-seat digest content from night table state."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import List, Optional, Tuple
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.messaging.enums import MessageType
from app.domain.night.entity import (
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.organization.entity import Organization
from app.domain.shared.entity import NightBookingStatus, NightOccurrenceStatus, NightTableStatus
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.digest_types import DigestTableRow, DigestVenueGroup, OpenSeatDigest


def occurrence_local_date(starts_at: datetime, tz_name: str):
    return starts_at.astimezone(ZoneInfo(tz_name)).date()


def local_send_deadline(
    run_local_date,
    local_send_time: time,
    tz_name: str,
) -> datetime:
    tz = ZoneInfo(tz_name)
    local_dt = datetime.combine(run_local_date, local_send_time, tzinfo=tz)
    return local_dt.astimezone(ZoneInfo("UTC"))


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
    now_utc: datetime,
    tz_name: str,
    schedule_send_time: time,
) -> Tuple[datetime, datetime, datetime.date]:
    """Return window_start, window_end, run_local_date for the current send cycle."""
    tz = ZoneInfo(tz_name)
    now_local = now_utc.astimezone(tz)
    run_local_date = now_local.date()

    from app.domain.messaging.enums import MessageChannel

    latest = await repo.get_latest_run(
        organization_id,
        MessageType.OPEN_SEAT_DIGEST,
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


class OpenSeatDigestBuilder:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)

    async def build(
        self,
        organization_id: UUID,
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OpenSeatDigest:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")

        schedule = await self.repo.ensure_schedule(organization_id)
        if window_start is None or window_end is None:
            window_start, window_end, _ = await resolve_message_window(
                self.repo,
                organization_id,
                now_utc,
                org.timezone,
                schedule.local_send_time,
            )

        target_date = await resolve_target_date(
            self.db, organization_id, org.timezone, now_utc
        )
        digest = OpenSeatDigest(
            organization_id=organization_id,
            org_slug=org.slug,
            target_date=target_date,
            window_start=window_start,
            window_end=window_end,
        )
        if target_date is None:
            return digest

        tz = ZoneInfo(org.timezone)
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
                NightTable.last_full_at.isnot(None),
                NightTable.last_full_at > window_start,
                NightTable.last_full_at <= window_end,
            )
            .options(selectinload(NightTable.occurrence))
            .order_by(Venue.name, Room.name, RoomTable.label, NightTable.title)
        )
        result = await self.db.execute(stmt)
        venue_map: dict[UUID, DigestVenueGroup] = {}

        for table, occ, venue, room, room_table, confirmed_count in result.all():
            local_date = occ.starts_at.astimezone(tz).date()
            if local_date != target_date:
                continue
            if confirmed_count >= table.max_players:
                continue

            row = DigestTableRow(
                table_id=table.id,
                title=table.title,
                confirmed_count=int(confirmed_count),
                max_players=int(table.max_players),
                venue_id=venue.id,
                venue_name=venue.name,
                room_name=room.name,
                table_label=room_table.label,
            )
            group = venue_map.get(venue.id)
            if not group:
                group = DigestVenueGroup(
                    venue_id=venue.id, venue_name=venue.name, tables=[]
                )
                venue_map[venue.id] = group
            group.tables.append(row)

        digest.venue_groups = list(venue_map.values())
        return digest

    async def build_from_table_ids(
        self,
        organization_id: UUID,
        table_ids: List[UUID],
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OpenSeatDigest:
        """Rebuild digest for specific tables (e.g. today's INTERNAL run), omitting full tables."""
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")
        if not table_ids:
            return OpenSeatDigest(
                organization_id=organization_id,
                org_slug=org.slug,
                target_date=None,
                window_start=window_start or now_utc,
                window_end=window_end or now_utc,
            )

        tz = ZoneInfo(org.timezone)
        target_date = await resolve_target_date(
            self.db, organization_id, org.timezone, now_utc
        )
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
                NightTable.id.in_(table_ids),
                NightTable.status == NightTableStatus.PUBLISHED.value,
            )
            .order_by(Venue.name, Room.name, RoomTable.label, NightTable.title)
        )
        result = await self.db.execute(stmt)
        venue_map: dict[UUID, DigestVenueGroup] = {}
        digest = OpenSeatDigest(
            organization_id=organization_id,
            org_slug=org.slug,
            target_date=target_date,
            window_start=window_start or now_utc,
            window_end=window_end or now_utc,
        )
        for table, occ, venue, room, room_table, confirmed_count in result.all():
            if table.max_players is None:
                continue
            if target_date is not None:
                if occ.starts_at.astimezone(tz).date() != target_date:
                    continue
            if confirmed_count >= table.max_players:
                continue
            row = DigestTableRow(
                table_id=table.id,
                title=table.title,
                confirmed_count=int(confirmed_count),
                max_players=int(table.max_players),
                venue_id=venue.id,
                venue_name=venue.name,
                room_name=room.name,
                table_label=room_table.label,
            )
            group = venue_map.get(venue.id)
            if not group:
                group = DigestVenueGroup(
                    venue_id=venue.id, venue_name=venue.name, tables=[]
                )
                venue_map[venue.id] = group
            group.tables.append(row)
        digest.venue_groups = list(venue_map.values())
        return digest