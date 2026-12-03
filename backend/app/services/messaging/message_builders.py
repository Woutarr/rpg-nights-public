"""Build organisation message digest payloads."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import List, Optional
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
from app.domain.shared.entity import (
    NightBookingStatus,
    NightOccurrenceStatus,
    NightTableStatus,
)
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.builder_common import (
    format_local_start,
    org_has_night_on_local_date,
    resolve_message_window,
    resolve_target_date,
    rows_to_venue_groups,
)
from app.services.messaging.digest_types import (
    CancellationLine,
    DigestDateGroup,
    DigestTableRow,
    DigestVenueGroup,
    OrgMessageDigest,
)


class _BaseMessageBuilder:
    message_type: MessageType

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)

    def _empty_digest(
        self,
        org,
        *,
        now_utc: datetime,
        window_start: datetime,
        window_end: datetime,
        target_date=None,
    ) -> OrgMessageDigest:
        return OrgMessageDigest(
            organization_id=org.id,
            org_slug=org.slug,
            message_type=self.message_type,
            target_date=target_date,
            window_start=window_start,
            window_end=window_end,
        )

    async def _resolve_window(
        self,
        organization_id: UUID,
        now_utc: datetime,
        tz_name: str,
        send_time,
        window_start: Optional[datetime],
        window_end: Optional[datetime],
    ):
        if window_start is not None and window_end is not None:
            run_local_date = now_utc.astimezone(ZoneInfo(tz_name)).date()
            return window_start, window_end, run_local_date
        return await resolve_message_window(
            self.repo,
            organization_id,
            self.message_type,
            now_utc,
            tz_name,
            send_time,
        )


class OpenSeatDigestBuilder(_BaseMessageBuilder):
    message_type = MessageType.OPEN_SEAT_DIGEST

    async def build(
        self,
        organization_id: UUID,
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OrgMessageDigest:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")
        schedule = await self.repo.ensure_schedule(
            organization_id, MessageType.OPEN_SEAT_DIGEST
        )
        window_start, window_end, _ = await self._resolve_window(
            organization_id,
            now_utc,
            org.timezone,
            schedule.local_send_time,
            window_start,
            window_end,
        )
        target_date = await resolve_target_date(
            self.db, organization_id, org.timezone, now_utc
        )
        digest = self._empty_digest(
            org,
            now_utc=now_utc,
            window_start=window_start,
            window_end=window_end,
            target_date=target_date,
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
        digest.venue_groups = rows_to_venue_groups(
            list(result.all()), org.timezone, date_filter=target_date
        )
        for group in digest.venue_groups:
            group.tables = [r for r in group.tables if not r.is_full]
        digest.venue_groups = [
            g for g in digest.venue_groups if g.tables
        ]
        return digest

    async def build_from_table_ids(
        self,
        organization_id: UUID,
        table_ids: List[UUID],
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OrgMessageDigest:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")
        if not table_ids:
            return self._empty_digest(
                org,
                now_utc=now_utc,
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
        digest = self._empty_digest(
            org,
            now_utc=now_utc,
            window_start=window_start or now_utc,
            window_end=window_end or now_utc,
            target_date=target_date,
        )
        venue_map: dict[UUID, DigestVenueGroup] = {}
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


class NewTablesDigestBuilder(_BaseMessageBuilder):
    message_type = MessageType.NEW_TABLES

    async def build(
        self,
        organization_id: UUID,
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OrgMessageDigest:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")
        schedule = await self.repo.ensure_schedule(
            organization_id, MessageType.NEW_TABLES
        )
        window_start, window_end, _ = await self._resolve_window(
            organization_id,
            now_utc,
            org.timezone,
            schedule.local_send_time,
            window_start,
            window_end,
        )
        digest = self._empty_digest(
            org,
            now_utc=now_utc,
            window_start=window_start,
            window_end=window_end,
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
                NightTable.status == NightTableStatus.PUBLISHED.value,
                NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
                NightOccurrence.ends_at > now_utc,
                NightTable.published_at.isnot(None),
                NightTable.published_at > window_start,
                NightTable.published_at <= window_end,
            )
            .order_by(NightOccurrence.starts_at, Venue.name, NightTable.title)
        )
        result = await self.db.execute(stmt)
        digest.date_groups = _rows_to_date_groups(list(result.all()), org.timezone)
        return digest

    async def build_from_table_ids(self, organization_id, table_ids, **kwargs):
        return await self.build(organization_id, **kwargs)


class CancellationsDigestBuilder(_BaseMessageBuilder):
    message_type = MessageType.CANCELLATIONS

    async def build(
        self,
        organization_id: UUID,
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OrgMessageDigest:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")
        schedule = await self.repo.ensure_schedule(
            organization_id, MessageType.CANCELLATIONS
        )
        window_start, window_end, _ = await self._resolve_window(
            organization_id,
            now_utc,
            org.timezone,
            schedule.local_send_time,
            window_start,
            window_end,
        )
        digest = self._empty_digest(
            org,
            now_utc=now_utc,
            window_start=window_start,
            window_end=window_end,
        )
        tz = ZoneInfo(org.timezone)
        cancelled_occurrences: set[UUID] = set()
        occ_stmt = (
            select(NightOccurrence)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .where(
                NightSeries.organization_id == organization_id,
                NightOccurrence.status == NightOccurrenceStatus.CANCELLED.value,
                NightOccurrence.cancelled_at.isnot(None),
                NightOccurrence.cancelled_at > window_start,
                NightOccurrence.cancelled_at <= window_end,
            )
        )
        occ_result = await self.db.execute(occ_stmt)
        for occ in occ_result.scalars().all():
            cancelled_occurrences.add(occ.id)
            local_date = occ.starts_at.astimezone(tz).date()
            digest.cancellations.append(
                CancellationLine(
                    kind="occurrence",
                    local_date=local_date,
                    occurrence_id=occ.id,
                )
            )

        table_stmt = (
            select(NightTable, NightOccurrence)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .where(
                NightSeries.organization_id == organization_id,
                NightTable.status == NightTableStatus.CANCELLED.value,
                NightTable.status_before_cancel == NightTableStatus.PUBLISHED.value,
                NightTable.cancelled_at.isnot(None),
                NightTable.cancelled_at > window_start,
                NightTable.cancelled_at <= window_end,
            )
        )
        table_result = await self.db.execute(table_stmt)
        for table, occ in table_result.all():
            if occ.id in cancelled_occurrences:
                continue
            pub = table.published_at
            if (
                pub is not None
                and pub > window_start
                and pub <= window_end
                and table.cancelled_at is not None
                and table.cancelled_at > window_start
                and table.cancelled_at <= window_end
            ):
                continue
            local_date = occ.starts_at.astimezone(tz).date()
            digest.cancellations.append(
                CancellationLine(
                    kind="table",
                    local_date=local_date,
                    title=table.title,
                    table_id=table.id,
                )
            )
        digest.cancellations.sort(key=lambda c: (c.local_date, c.kind, c.title or ""))
        return digest

    async def build_from_table_ids(self, organization_id, table_ids, **kwargs):
        return await self.build(organization_id, **kwargs)


class AvailableSessionsDigestBuilder(_BaseMessageBuilder):
    message_type = MessageType.AVAILABLE_SESSIONS

    async def build(
        self,
        organization_id: UUID,
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OrgMessageDigest:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")
        schedule = await self.repo.ensure_schedule(
            organization_id, MessageType.AVAILABLE_SESSIONS
        )
        window_start, window_end, _ = await self._resolve_window(
            organization_id,
            now_utc,
            org.timezone,
            schedule.local_send_time,
            window_start,
            window_end,
        )
        digest = self._empty_digest(
            org,
            now_utc=now_utc,
            window_start=window_start,
            window_end=window_end,
        )
        tz = ZoneInfo(org.timezone)
        range_end = now_utc + timedelta(days=7)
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
                NightOccurrence.ends_at > now_utc,
                NightOccurrence.starts_at <= range_end,
                NightTable.max_players.isnot(None),
            )
            .order_by(NightOccurrence.starts_at, Venue.name, NightTable.title)
        )
        result = await self.db.execute(stmt)
        date_groups = _rows_to_date_groups(list(result.all()), org.timezone)
        for dg in date_groups:
            for vg in dg.venue_groups:
                vg.tables = [r for r in vg.tables if not r.is_full]
            dg.venue_groups = [g for g in dg.venue_groups if g.tables]
        digest.date_groups = [dg for dg in date_groups if dg.venue_groups]
        digest.target_date = digest.date_groups[0].night_date if digest.date_groups else None
        return digest

    async def build_from_table_ids(self, organization_id, table_ids, **kwargs):
        return await self.build(organization_id, **kwargs)


class DayBeforeReminderBuilder(_BaseMessageBuilder):
    message_type = MessageType.DAY_BEFORE_REMINDER

    async def build(
        self,
        organization_id: UUID,
        *,
        now_utc: Optional[datetime] = None,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
    ) -> OrgMessageDigest:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise ValueError("Organization not found")
        schedule = await self.repo.ensure_schedule(
            organization_id, MessageType.DAY_BEFORE_REMINDER
        )
        tz = ZoneInfo(org.timezone)
        now_local = now_utc.astimezone(tz)
        tomorrow = now_local.date() + timedelta(days=1)
        window_start = window_start or now_utc
        window_end = window_end or now_utc
        digest = self._empty_digest(
            org,
            now_utc=now_utc,
            window_start=window_start,
            window_end=window_end,
            target_date=tomorrow,
        )
        if not await org_has_night_on_local_date(
            self.db, organization_id, org.timezone, tomorrow, now_utc
        ):
            return digest

        confirmed_subq = (
            select(
                NightBooking.night_table_id.label("table_id"),
                func.count(NightBooking.id).label("confirmed_count"),
            )
            .where(NightBooking.status == NightBookingStatus.CONFIRMED.value)
            .group_by(NightBooking.night_table_id)
            .subquery()
        )
        day_start = datetime.combine(tomorrow, time.min, tzinfo=tz)
        day_end = datetime.combine(tomorrow, time.max, tzinfo=tz)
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
                NightOccurrence.starts_at >= day_start.astimezone(ZoneInfo("UTC")),
                NightOccurrence.starts_at <= day_end.astimezone(ZoneInfo("UTC")),
            )
            .order_by(Venue.name, Room.name, NightTable.title)
        )
        result = await self.db.execute(stmt)
        digest.venue_groups = rows_to_venue_groups(
            list(result.all()), org.timezone, date_filter=tomorrow
        )
        if digest.venue_groups:
            earliest_stmt = (
                select(NightOccurrence.starts_at)
                .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
                .where(
                    NightSeries.organization_id == organization_id,
                    NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
                    NightOccurrence.starts_at >= day_start.astimezone(ZoneInfo("UTC")),
                    NightOccurrence.starts_at <= day_end.astimezone(ZoneInfo("UTC")),
                )
                .order_by(NightOccurrence.starts_at.asc())
                .limit(1)
            )
            earliest = (await self.db.execute(earliest_stmt)).scalar_one_or_none()
            if earliest is not None:
                for group in digest.venue_groups:
                    for row in group.tables:
                        row.starts_at_local = format_local_start(earliest, org.timezone)
        return digest

    async def build_from_table_ids(self, organization_id, table_ids, **kwargs):
        return await self.build(organization_id, **kwargs)


def _rows_to_date_groups(rows: List[tuple], tz_name: str) -> List[DigestDateGroup]:
    tz = ZoneInfo(tz_name)
    by_date: dict = {}
    for table, occ, venue, room, room_table, confirmed_count in rows:
        if table.max_players is None:
            continue
        local_date = occ.starts_at.astimezone(tz).date()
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
        dg = by_date.get(local_date)
        if not dg:
            dg = DigestDateGroup(
                night_date=local_date,
                starts_at_local=format_local_start(occ.starts_at, tz_name),
                venue_groups=[],
            )
            by_date[local_date] = dg
        venue_map = {g.venue_id: g for g in dg.venue_groups}
        group = venue_map.get(venue.id)
        if not group:
            group = DigestVenueGroup(
                venue_id=venue.id, venue_name=venue.name, tables=[]
            )
            dg.venue_groups.append(group)
            venue_map[venue.id] = group
        group.tables.append(row)
    return [by_date[d] for d in sorted(by_date.keys())]