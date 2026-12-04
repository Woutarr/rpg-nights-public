"""Payment collection views for a single club night (org-local date)."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import (
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
)
from app.domain.night.schemas import (
    NightPaymentCollectorPlayerRead,
    NightPaymentCollectorSessionRead,
    NightPaymentDateOptionRead,
    NightPaymentsNightRead,
    NightPaymentsTableUpdateRead,
)
from app.domain.organization.entity import Organization
from app.domain.shared.entity import NightBookingStatus, NightTableStatus
from app.domain.user.entity import User
from app.services.night.archive import occurrence_local_date
from app.services.organization_membership import OrganizationMembershipService


def local_day_utc_bounds(local_day: date, tz_name: str) -> tuple[datetime, datetime]:
    tz = ZoneInfo(tz_name)
    start = datetime.combine(local_day, time.min, tzinfo=tz).astimezone(
        ZoneInfo("UTC")
    )
    end = datetime.combine(local_day, time.max, tzinfo=tz).astimezone(ZoneInfo("UTC"))
    return start, end


class NightPaymentCollectorService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_night(
        self,
        user: User,
        organization_id: UUID,
        requested_date: Optional[date],
    ) -> NightPaymentsNightRead:
        org = await self.db.get(Organization, organization_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        mem_svc = OrganizationMembershipService(self.db)
        await mem_svc.assert_can_collect_payments_for_org(user, organization_id)

        tz_name = org.timezone
        date_options = await self._session_date_options(organization_id, tz_name)
        session_dates = [opt.date for opt in date_options]
        resolved = self._resolve_date(session_dates, tz_name, requested_date)

        sessions = await self._sessions_for_date(
            organization_id, resolved, tz_name
        )
        return NightPaymentsNightRead(
            organization_id=organization_id,
            organization_timezone=tz_name,
            date=resolved,
            dates=date_options,
            sessions=sessions,
        )

    async def table_update_read(
        self, night_table_id: UUID
    ) -> NightPaymentsTableUpdateRead:
        table = await self.db.get(NightTable, night_table_id)
        if table is None:
            raise HTTPException(status_code=404, detail="Night table not found")
        players, paid_count, confirmed_count = await self._players_for_table(
            night_table_id
        )
        return NightPaymentsTableUpdateRead(
            night_table_id=night_table_id,
            status=table.status,
            paid_count=paid_count,
            confirmed_count=confirmed_count,
            players=players,
        )

    def _resolve_date(
        self,
        session_dates: list[date],
        tz_name: str,
        requested: Optional[date],
    ) -> date:
        if requested is not None:
            return requested
        today = datetime.now(ZoneInfo(tz_name)).date()
        if not session_dates:
            return today
        date_set = set(session_dates)
        if today in date_set:
            return today
        past = [d for d in session_dates if d < today]
        if past:
            return max(past)
        return max(session_dates)

    async def _session_date_options(
        self, organization_id: UUID, tz_name: str
    ) -> list[NightPaymentDateOptionRead]:
        result = await self.db.execute(
            select(NightOccurrence.starts_at)
            .join(NightTable, NightTable.occurrence_id == NightOccurrence.id)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .where(
                NightSeries.organization_id == organization_id,
                NightSeries.player_payments_enabled.is_(True),
                NightTable.status != NightTableStatus.CANCELLED.value,
                NightOccurrence.starts_at.isnot(None),
            )
        )
        earliest_by_date: dict[date, datetime] = {}
        for starts_at in result.scalars().all():
            local = occurrence_local_date(starts_at, tz_name)
            existing = earliest_by_date.get(local)
            if existing is None or starts_at < existing:
                earliest_by_date[local] = starts_at
        return [
            NightPaymentDateOptionRead(date=d, starts_at=earliest_by_date[d])
            for d in sorted(earliest_by_date)
        ]

    async def _session_local_dates(
        self, organization_id: UUID, tz_name: str
    ) -> list[date]:
        result = await self.db.execute(
            select(NightOccurrence.starts_at)
            .join(NightTable, NightTable.occurrence_id == NightOccurrence.id)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .where(
                NightSeries.organization_id == organization_id,
                NightSeries.player_payments_enabled.is_(True),
                NightTable.status != NightTableStatus.CANCELLED.value,
                NightOccurrence.starts_at.isnot(None),
            )
            .distinct()
        )
        rows = result.scalars().all()
        dates = {occurrence_local_date(row, tz_name) for row in rows}
        return sorted(dates)

    async def _sessions_for_date(
        self,
        organization_id: UUID,
        local_day: date,
        tz_name: str,
    ) -> list[NightPaymentCollectorSessionRead]:
        start_utc, end_utc = local_day_utc_bounds(local_day, tz_name)
        from app.domain.user.entity import User as UserEntity

        result = await self.db.execute(
            select(NightTable, NightOccurrence, UserEntity)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .join(UserEntity, NightTable.created_by_user_id == UserEntity.id)
            .where(
                NightSeries.organization_id == organization_id,
                NightSeries.player_payments_enabled.is_(True),
                NightTable.status != NightTableStatus.CANCELLED.value,
                NightOccurrence.starts_at >= start_utc,
                NightOccurrence.starts_at <= end_utc,
            )
            .order_by(NightOccurrence.starts_at, NightTable.title)
        )
        sessions: list[NightPaymentCollectorSessionRead] = []
        for table, _occ, host in result.all():
            players, paid_count, confirmed_count = await self._players_for_table(
                table.id
            )
            sessions.append(
                NightPaymentCollectorSessionRead(
                    night_table_id=table.id,
                    title=table.title,
                    host_name=host.full_name or host.email,
                    status=table.status,
                    confirmed_count=confirmed_count,
                    paid_count=paid_count,
                    players=players,
                )
            )
        return sessions

    async def _players_for_table(
        self, night_table_id: UUID
    ) -> tuple[list[NightPaymentCollectorPlayerRead], int, int]:
        result = await self.db.execute(
            select(NightBooking, User)
            .join(User, NightBooking.user_id == User.id)
            .where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
            .order_by(NightBooking.created_at)
        )
        players: list[NightPaymentCollectorPlayerRead] = []
        paid_count = 0
        for booking, user in result.all():
            if booking.paid:
                paid_count += 1
            players.append(
                NightPaymentCollectorPlayerRead(
                    booking_id=booking.id,
                    display_name=user.full_name or user.email,
                    paid=bool(booking.paid),
                    no_show=bool(booking.no_show),
                )
            )
        return players, paid_count, len(players)