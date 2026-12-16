"""Read-only session history for players, GMs, and org admins."""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.night_permissions import is_platform_admin
from app.domain.night.entity import (
    GameSystem,
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
)
from app.domain.night.schemas import (
    NightHistoryAdminRead,
    NightHistoryDetailRead,
    NightHistoryItemRead,
    NightHistoryParticipantRead,
)
from app.domain.organization.entity import Organization
from app.domain.shared.entity import (
    NightBookingStatus,
    NightCancelCause,
    NightOccurrenceStatus,
    NightTableStatus,
)
from app.domain.user.entity import User
from app.services.night_service import NightService
from app.services.organization_membership import OrganizationMembershipService


class NightHistoryService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._night = NightService(db)

    def _now_utc(self) -> datetime:
        return datetime.now(tz=ZoneInfo("UTC"))

    def _past_filters(self, now_utc: datetime):
        return (
            NightOccurrence.ends_at < now_utc,
            NightTable.status != NightTableStatus.CANCELLED.value,
            NightOccurrence.status != NightOccurrenceStatus.CANCELLED.value,
            NightTable.occurrence_id.isnot(None),
        )

    def _base_join(self):
        return (
            select(
                NightTable,
                NightOccurrence,
                NightSeries,
                Organization,
                User,
                GameSystem,
            )
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .join(Organization, NightSeries.organization_id == Organization.id)
            .join(User, NightTable.created_by_user_id == User.id)
            .outerjoin(GameSystem, NightTable.game_system_id == GameSystem.id)
            .where(Organization.archived_at.is_(None))
        )

    def _booking_stats_subquery(self):
        paid_sum = func.sum(
            case(
                (NightBooking.paid.is_(True), 1),
                else_=0,
            )
        )
        return (
            select(
                NightBooking.night_table_id.label("night_table_id"),
                func.count(NightBooking.id).label("confirmed_count"),
                paid_sum.label("paid_count"),
            )
            .where(NightBooking.status == NightBookingStatus.CONFIRMED.value)
            .group_by(NightBooking.night_table_id)
            .subquery()
        )

    async def _row_to_item(
        self,
        table: NightTable,
        occ: NightOccurrence,
        org: Organization,
        host: User,
        system: Optional[GameSystem],
        confirmed_count: int,
        *,
        viewer_role: Literal["PLAYER", "HOST"],
    ) -> NightHistoryItemRead:
        venue_path = await self._night.venue_path_for_room_table(table.room_table_id)
        return NightHistoryItemRead(
            id=table.id,
            title=table.title,
            status=table.status,
            organization_id=org.id,
            organization_name=org.name,
            organization_timezone=org.timezone,
            occurrence_starts_at=occ.starts_at,
            occurrence_ends_at=occ.ends_at,
            game_system_name=system.name if system else None,
            venue_path=venue_path,
            host_name=host.full_name or host.email,
            confirmed_count=confirmed_count,
            viewer_role=viewer_role,
        )

    async def list_played(
        self, user: User, *, skip: int = 0, limit: int = 20
    ) -> tuple[list[NightHistoryItemRead], int]:
        await self._night.run_archive_sweep()
        now_utc = self._now_utc()
        stats = self._booking_stats_subquery()

        base = (
            self._base_join()
            .join(
                NightBooking,
                (NightBooking.night_table_id == NightTable.id)
                & (NightBooking.user_id == user.id)
                & (NightBooking.status == NightBookingStatus.CONFIRMED.value),
            )
            .outerjoin(stats, stats.c.night_table_id == NightTable.id)
            .where(*self._past_filters(now_utc))
        )

        total = (
            await self.db.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()

        query = (
            base.add_columns(
                func.coalesce(stats.c.confirmed_count, 0).label("confirmed_count"),
            )
            .order_by(NightOccurrence.starts_at.desc())
            .offset(skip)
            .limit(limit)
        )
        rows = (await self.db.execute(query)).all()
        items: list[NightHistoryItemRead] = []
        for table, occ, _series, org, host, system, confirmed_count in rows:
            items.append(
                await self._row_to_item(
                    table,
                    occ,
                    org,
                    host,
                    system,
                    int(confirmed_count or 0),
                    viewer_role="PLAYER",
                )
            )
        return items, int(total)

    async def list_hosted(
        self, user: User, *, skip: int = 0, limit: int = 20
    ) -> tuple[list[NightHistoryItemRead], int]:
        await self._night.run_archive_sweep()
        now_utc = self._now_utc()
        stats = self._booking_stats_subquery()

        base = (
            self._base_join()
            .outerjoin(stats, stats.c.night_table_id == NightTable.id)
            .where(
                *self._past_filters(now_utc),
                NightTable.created_by_user_id == user.id,
            )
        )

        total = (
            await self.db.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()

        query = (
            base.add_columns(
                func.coalesce(stats.c.confirmed_count, 0).label("confirmed_count"),
            )
            .order_by(NightOccurrence.starts_at.desc())
            .offset(skip)
            .limit(limit)
        )
        rows = (await self.db.execute(query)).all()
        items: list[NightHistoryItemRead] = []
        for table, occ, _series, org, host, system, confirmed_count in rows:
            items.append(
                await self._row_to_item(
                    table,
                    occ,
                    org,
                    host,
                    system,
                    int(confirmed_count or 0),
                    viewer_role="HOST",
                )
            )
        return items, int(total)

    async def list_admin(
        self,
        user: User,
        *,
        organization_id: Optional[UUID] = None,
        search: Optional[str] = None,
        game_system_id: Optional[UUID] = None,
        host_user_id: Optional[UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        status_filter: Optional[str] = None,
        attention: Optional[Literal["unpaid", "started", "cancelled"]] = None,
        sort: str = "-starts_at",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[NightHistoryAdminRead], int]:
        await self._night.run_archive_sweep()
        now_utc = self._now_utc()
        stats = self._booking_stats_subquery()

        query = (
            self._base_join()
            .outerjoin(stats, stats.c.night_table_id == NightTable.id)
            .where(NightTable.occurrence_id.isnot(None))
        )

        admin_org_ids = await self._night._admin_organization_ids(user)
        if admin_org_ids is not None:
            if not admin_org_ids:
                return [], 0
            query = query.where(Organization.id.in_(admin_org_ids))
        if organization_id is not None:
            query = query.where(Organization.id == organization_id)

        if game_system_id is not None:
            query = query.where(NightTable.game_system_id == game_system_id)
        if host_user_id is not None:
            query = query.where(NightTable.created_by_user_id == host_user_id)
        if date_from is not None:
            query = query.where(NightOccurrence.starts_at >= date_from)
        if date_to is not None:
            query = query.where(NightOccurrence.starts_at <= date_to)

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            query = query.where(
                or_(
                    NightTable.title.ilike(pattern),
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                    GameSystem.name.ilike(pattern),
                )
            )

        if status_filter:
            query = query.where(NightTable.status == status_filter)

        if attention == "cancelled":
            query = query.where(NightTable.status == NightTableStatus.CANCELLED.value)
        elif attention == "unpaid":
            query = query.where(
                NightTable.status == NightTableStatus.SESSION_COMPLETED.value,
                NightSeries.player_payments_enabled.is_(True),
            )
        elif attention == "started":
            query = query.where(
                NightTable.status == NightTableStatus.PUBLISHED.value,
                NightOccurrence.starts_at <= now_utc,
            )

        if sort == "title":
            order = (NightTable.title.asc(),)
        elif sort == "-title":
            order = (NightTable.title.desc(),)
        elif sort == "starts_at":
            order = (NightOccurrence.starts_at.asc(),)
        else:
            order = (NightOccurrence.starts_at.desc(),)

        total = (
            await self.db.execute(select(func.count()).select_from(query.subquery()))
        ).scalar_one()

        rows = (
            await self.db.execute(
                query.add_columns(
                    func.coalesce(stats.c.confirmed_count, 0).label("confirmed_count"),
                    func.coalesce(stats.c.paid_count, 0).label("paid_count"),
                )
                .order_by(*order)
                .offset(skip)
                .limit(limit)
            )
        ).all()

        items: list[NightHistoryAdminRead] = []
        for (
            table,
            occ,
            series,
            org,
            host,
            system,
            confirmed_count,
            paid_count,
        ) in rows:
            venue_path = await self._night.venue_path_for_room_table(
                table.room_table_id
            )
            can_restore = (
                table.status == NightTableStatus.CANCELLED.value
                and table.cancel_cause == NightCancelCause.ADMIN.value
                and bool(table.status_before_cancel)
            )
            items.append(
                NightHistoryAdminRead(
                    id=table.id,
                    title=table.title,
                    status=table.status,
                    organization_id=org.id,
                    organization_name=org.name,
                    organization_timezone=org.timezone,
                    occurrence_starts_at=occ.starts_at,
                    occurrence_ends_at=occ.ends_at,
                    game_system_name=system.name if system else None,
                    venue_path=venue_path,
                    host_name=host.full_name or host.email,
                    host_user_id=host.id,
                    confirmed_count=int(confirmed_count or 0),
                    paid_count=int(paid_count or 0),
                    viewer_role="HOST",
                    can_restore=can_restore,
                    player_payments_enabled=bool(series.player_payments_enabled),
                )
            )
        return items, int(total)

    async def _viewer_can_access(
        self, viewer: User, table: NightTable, org_id: UUID
    ) -> tuple[bool, bool]:
        """Return (can_access, can_see_payments)."""
        if await is_platform_admin(viewer, self.db):
            return True, True
        mem = OrganizationMembershipService(self.db)
        if await mem.can_manage_org(viewer, org_id):
            return True, True
        if table.created_by_user_id == viewer.id:
            return True, False
        result = await self.db.execute(
            select(NightBooking.id).where(
                NightBooking.night_table_id == table.id,
                NightBooking.user_id == viewer.id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
        )
        if result.scalar_one_or_none() is not None:
            return True, False
        return False, False

    async def get_detail(
        self, night_table_id: UUID, viewer: User
    ) -> NightHistoryDetailRead:
        await self._night.run_archive_sweep()
        now_utc = self._now_utc()

        result = await self.db.execute(
            self._base_join().where(NightTable.id == night_table_id)
        )
        row = result.one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Night table not found")
        table, occ, series, org, host, system = row
        can_access, can_see_payments = await self._viewer_can_access(
            viewer, table, org.id
        )
        if not series.player_payments_enabled:
            can_see_payments = False
        if not can_access:
            raise HTTPException(status_code=404, detail="Night table not found")

        mem = OrganizationMembershipService(self.db)
        is_admin_viewer = can_access and (
            await is_platform_admin(viewer, self.db)
            or await mem.can_manage_org(viewer, org.id)
        )
        if not is_admin_viewer and (
            occ.ends_at >= now_utc
            or table.status == NightTableStatus.CANCELLED.value
            or occ.status == NightOccurrenceStatus.CANCELLED.value
        ):
            raise HTTPException(status_code=404, detail="Night table not found")

        viewer_role: Literal["PLAYER", "HOST"] = (
            "HOST" if table.created_by_user_id == viewer.id else "PLAYER"
        )
        confirmed_count, _ = await self._night.booking_counts(table.id)
        venue_path = await self._night.venue_path_for_room_table(table.room_table_id)

        host_participant = NightHistoryParticipantRead(
            user_id=host.id,
            display_name=host.full_name or host.email,
            paid=None,
        )

        booking_rows = await self.db.execute(
            select(NightBooking, User)
            .join(User, NightBooking.user_id == User.id)
            .where(
                NightBooking.night_table_id == table.id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
            .order_by(NightBooking.created_at)
        )
        confirmed_players: list[NightHistoryParticipantRead] = []
        for booking, player in booking_rows.all():
            paid: Optional[bool] = booking.paid if can_see_payments else None
            no_show: Optional[bool] = (
                booking.no_show if can_see_payments else None
            )
            confirmed_players.append(
                NightHistoryParticipantRead(
                    user_id=player.id,
                    display_name=player.full_name or player.email,
                    paid=paid,
                    no_show=no_show,
                    booking_id=booking.id if can_see_payments else None,
                )
            )

        can_restore = (
            is_admin_viewer
            and table.status == NightTableStatus.CANCELLED.value
            and table.cancel_cause == NightCancelCause.ADMIN.value
            and bool(table.status_before_cancel)
        )

        return NightHistoryDetailRead(
            id=table.id,
            title=table.title,
            status=table.status,
            player_payments_enabled=bool(series.player_payments_enabled),
            organization_id=org.id,
            organization_name=org.name,
            organization_timezone=org.timezone,
            occurrence_starts_at=occ.starts_at,
            occurrence_ends_at=occ.ends_at,
            game_system_name=system.name if system else None,
            venue_path=venue_path,
            host_name=host.full_name or host.email,
            confirmed_count=confirmed_count,
            viewer_role=viewer_role,
            description=table.description,
            language=table.language,
            min_age=table.min_age,
            min_players=table.min_players,
            max_players=table.max_players,
            host=host_participant,
            confirmed_players=confirmed_players,
            can_restore=can_restore,
            status_before_cancel=(
                table.status_before_cancel if is_admin_viewer else None
            ),
        )