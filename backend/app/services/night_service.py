"""Club night business logic."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Literal, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.night.entity import (
    GameSystem,
    GameSystemAlias,
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightSeriesSpotClosure,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.night.schemas import (
    GameSystemCreate,
    GameSystemMergeRequest,
    NightOccurrenceRead,
    NightSeriesCreate,
    NightSeriesDeletionPreview,
    NightSeriesRead,
    NightSeriesUpdate,
    NightTableAdminRead,
    NightTableCloseRequest,
    NightTableCreate,
    NightTableParticipantRead,
    NightTableUpdate,
)
from app.domain.shared.entity import (
    GlobalRole,
    NightBookingStatus,
    NightCancelCause,
    NightOccurrenceStatus,
    NightSeriesFrequency,
    NightTableStatus,
)
from app.api.deps.night_permissions import (
    assert_can_cancel_night_table,
    assert_can_edit_night_table,
    is_platform_admin,
)
from app.services.night.archive import occurrence_local_date, org_week_start
from app.services.night.draft_seat_hold import draft_hold_active
from app.services.organization_membership import (
    HOST_ROLES,
    OrganizationMembershipService,
)
from app.domain.shared.entity import OrganizationMembershipRole
from app.domain.organization.entity import Organization
from app.domain.organization.schemas import HomePreviewOrgRowRead, HomePreviewTableRead
from app.services.media_urls import icon_url_for_media_id
from app.services.night_table_serialization import resolve_cover_image_url
from app.domain.user.entity import User
from app.services.night.game_system_normalize import normalize_game_system_name
from app.services.night.html_sanitize import sanitize_night_table_description
from app.services.night.recurrence import (
    next_open_occurrence_local_dates,
    occurrence_bounds_for_date,
)

ADMIN_PLANNING_OCCURRENCES = 4


class NightService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._email_tasks: list[dict] = []
        self._overlap_email_booking_ids: list[str] = []

    def consume_overlap_email_booking_ids(self) -> list[str]:
        ids = self._overlap_email_booking_ids[:]
        self._overlap_email_booking_ids.clear()
        return ids

    def consume_email_tasks(self) -> list[dict]:
        tasks = self._email_tasks[:]
        self._email_tasks.clear()
        return tasks

    def _queue_email(self, kind: str, **payload: object) -> None:
        self._email_tasks.append({"kind": kind, **payload})

    # ------------------------------------------------------------------ venues
    async def list_venues(self, organization_id: UUID) -> list[Venue]:
        result = await self.db.execute(
            select(Venue)
            .where(Venue.organization_id == organization_id)
            .order_by(Venue.name)
        )
        return list(result.scalars().all())

    async def create_venue(
        self, organization_id: UUID, name: str, address: Optional[str]
    ) -> Venue:
        venue = Venue(organization_id=organization_id, name=name, address=address)
        self.db.add(venue)
        await self.db.commit()
        await self.db.refresh(venue)
        return venue

    async def update_venue(
        self,
        venue_id: UUID,
        *,
        name: Optional[str] = None,
        address: object = "__unset__",
    ) -> Venue:
        venue = await self.db.get(Venue, venue_id)
        if venue is None:
            raise HTTPException(status_code=404, detail="Venue not found")
        if name is not None:
            venue.name = name
        if address != "__unset__":
            venue.address = address if address else None
        await self.db.commit()
        await self.db.refresh(venue)
        return venue

    async def delete_venue(self, venue_id: UUID) -> None:
        venue = await self.db.get(Venue, venue_id)
        if venue is None:
            raise HTTPException(status_code=404, detail="Venue not found")
        await self._assert_no_sessions_on_venue(venue_id)
        await self.db.delete(venue)
        await self.db.commit()

    async def list_rooms(self, venue_id: UUID) -> list[Room]:
        result = await self.db.execute(
            select(Room).where(Room.venue_id == venue_id).order_by(Room.name)
        )
        return list(result.scalars().all())

    async def create_room(self, venue_id: UUID, name: str) -> Room:
        room = Room(venue_id=venue_id, name=name)
        self.db.add(room)
        await self.db.commit()
        await self.db.refresh(room)
        return room

    async def update_room(self, room_id: UUID, *, name: Optional[str] = None) -> Room:
        room = await self.db.get(Room, room_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if name is not None:
            room.name = name
        await self.db.commit()
        await self.db.refresh(room)
        return room

    async def delete_room(self, room_id: UUID) -> None:
        room = await self.db.get(Room, room_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        await self._assert_no_sessions_on_room(room_id)
        await self.db.delete(room)
        await self.db.commit()

    async def list_room_tables(self, room_id: UUID) -> list[RoomTable]:
        result = await self.db.execute(
            select(RoomTable).where(RoomTable.room_id == room_id).order_by(RoomTable.label)
        )
        return list(result.scalars().all())

    async def create_room_table(
        self, room_id: UUID, label: str, max_players: int = 6
    ) -> RoomTable:
        table = RoomTable(room_id=room_id, label=label, max_players=max_players)
        self.db.add(table)
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def update_room_table(
        self, room_table_id: UUID, *, label: Optional[str] = None, max_players: Optional[int] = None
    ) -> RoomTable:
        from app.services.night.venue_capacity import assert_room_table_cap_can_lower

        table = await self.db.get(RoomTable, room_table_id)
        if table is None:
            raise HTTPException(status_code=404, detail="Room table not found")
        if label is not None:
            table.label = label
        if max_players is not None:
            await assert_room_table_cap_can_lower(self.db, table, max_players)
            table.max_players = max_players
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def delete_room_table(self, room_table_id: UUID) -> None:
        table = await self.db.get(RoomTable, room_table_id)
        if table is None:
            raise HTTPException(status_code=404, detail="Room table not found")
        await self._assert_no_sessions_on_room_table(room_table_id)
        await self.db.delete(table)
        await self.db.commit()

    async def _room_table_ids_for_venue(self, venue_id: UUID) -> list[UUID]:
        result = await self.db.execute(
            select(RoomTable.id)
            .join(Room, RoomTable.room_id == Room.id)
            .where(Room.venue_id == venue_id)
        )
        return list(result.scalars().all())

    async def _room_table_ids_for_room(self, room_id: UUID) -> list[UUID]:
        result = await self.db.execute(
            select(RoomTable.id).where(RoomTable.room_id == room_id)
        )
        return list(result.scalars().all())

    async def _night_table_exists_for_room_tables(self, room_table_ids: list[UUID]) -> bool:
        if not room_table_ids:
            return False
        result = await self.db.execute(
            select(func.count())
            .select_from(NightTable)
            .where(
                NightTable.room_table_id.in_(room_table_ids),
                NightTable.room_table_id.is_not(None),
            )
        )
        return (result.scalar_one() or 0) > 0

    async def _assert_no_sessions_on_room_table(self, room_table_id: UUID) -> None:
        if await self._night_table_exists_for_room_tables([room_table_id]):
            raise HTTPException(
                status_code=409,
                detail="This table is still used by a session",
            )

    async def _assert_no_sessions_on_room(self, room_id: UUID) -> None:
        ids = await self._room_table_ids_for_room(room_id)
        if await self._night_table_exists_for_room_tables(ids):
            raise HTTPException(
                status_code=409,
                detail="This room is still used by a session",
            )

    async def _assert_no_sessions_on_venue(self, venue_id: UUID) -> None:
        ids = await self._room_table_ids_for_venue(venue_id)
        if await self._night_table_exists_for_room_tables(ids):
            raise HTTPException(
                status_code=409,
                detail="This venue is still used by a session",
            )

    async def _room_table_organization_id(self, room_table_id: UUID) -> UUID:
        result = await self.db.execute(
            select(Venue.organization_id)
            .join(Room, Room.venue_id == Venue.id)
            .join(RoomTable, RoomTable.room_id == Room.id)
            .where(RoomTable.id == room_table_id)
        )
        org_id = result.scalar_one_or_none()
        if org_id is None:
            raise HTTPException(status_code=404, detail="Room table not found")
        return org_id

    # ------------------------------------------------------------------ series
    def _ephemeral_series_from_create(self, data: NightSeriesCreate) -> NightSeries:
        from app.services.night.series_schedule_conflict import series_snapshot

        base = NightSeries(
            organization_id=data.organization_id,
            name=data.name,
            local_start_time=data.local_start_time,
            local_end_time=data.local_end_time,
            frequency=data.frequency.value,
            weekday=data.weekday,
            day_of_month=data.day_of_month,
            occurs_on=data.occurs_on,
            starts_on=data.starts_on,
            week_of_month=data.week_of_month,
            waitlist_enabled=data.waitlist_enabled,
            visible_occurrence_count=data.visible_occurrence_count,
            player_payments_enabled=data.player_payments_enabled,
            min_age=data.min_age,
            max_age=data.max_age,
        )
        return series_snapshot(base, room_table_ids=data.room_table_ids)

    def _candidate_from_update(
        self,
        series: NightSeries,
        payload: dict,
        room_table_ids: object,
    ) -> NightSeries:
        from app.services.night.series_schedule_conflict import series_snapshot

        overrides = {
            k: v
            for k, v in payload.items()
            if k not in ("overlap_resolution", "room_table_ids")
        }
        rt = room_table_ids if room_table_ids != "__unset__" else "__unset__"
        return series_snapshot(series, room_table_ids=rt, overrides=overrides)  # type: ignore[arg-type]

    async def _apply_overlap_resolution(
        self,
        candidate: NightSeries,
        resolution: object,
        conflicts: list[dict],
    ) -> None:
        from app.services.night.series_schedule_conflict import (
            apply_resolution_closures,
            find_conflicts_for_candidate,
            raise_conflict_http,
        )

        tz_name = await self._get_org_timezone(candidate.organization_id)
        email_ids = await apply_resolution_closures(
            self.db,
            candidate,
            resolution.other_series_id,
            resolution.action,
            conflicts,
            tz_name,
        )
        self._overlap_email_booking_ids.extend(email_ids)
        remaining = await find_conflicts_for_candidate(self.db, candidate)
        if remaining:
            raise_conflict_http(remaining)

    async def _post_series_materialize(self, series_id: UUID) -> None:
        from app.services.night.series_schedule_conflict import sync_auto_blocks_for_series

        series = await self._get_series(series_id)
        tz_name = await self._get_org_timezone(series.organization_id)
        email_ids = await sync_auto_blocks_for_series(self.db, series_id, tz_name)
        self._overlap_email_booking_ids.extend(email_ids)

    async def create_series(self, data: NightSeriesCreate) -> NightSeries:
        from app.services.night.age_policy import validate_series_age_bounds
        from app.services.night.series_locations import apply_series_room_tables
        from app.services.night.series_schedule_conflict import (
            find_conflicts_for_candidate,
            raise_conflict_http,
        )

        validate_series_age_bounds(data.min_age, data.max_age)
        if data.starts_on is None:
            tz_name = await self._get_org_timezone(data.organization_id)
            today = datetime.now(tz=ZoneInfo(tz_name)).date()
            data = data.model_copy(update={"starts_on": today})
        candidate = self._ephemeral_series_from_create(data)
        conflicts = await find_conflicts_for_candidate(self.db, candidate)
        if conflicts and data.overlap_resolution is None:
            raise_conflict_http(conflicts)

        series = NightSeries(
            organization_id=data.organization_id,
            name=data.name,
            local_start_time=data.local_start_time,
            local_end_time=data.local_end_time,
            frequency=data.frequency.value,
            weekday=data.weekday,
            day_of_month=data.day_of_month,
            occurs_on=data.occurs_on,
            starts_on=data.starts_on,
            week_of_month=data.week_of_month,
            waitlist_enabled=data.waitlist_enabled,
            visible_occurrence_count=data.visible_occurrence_count,
            player_payments_enabled=data.player_payments_enabled,
            min_age=data.min_age,
            max_age=data.max_age,
        )
        room_table_ids = data.room_table_ids
        self.db.add(series)
        await self.db.flush()
        if room_table_ids is not None:
            await apply_series_room_tables(self.db, series, room_table_ids)
        candidate = self._ephemeral_series_from_create(data)
        candidate.id = series.id
        candidate.locations_restricted = series.locations_restricted
        if conflicts and data.overlap_resolution is not None:
            await self._apply_overlap_resolution(
                candidate, data.overlap_resolution, conflicts
            )
        await self.db.commit()
        await self.db.refresh(series)
        await self.materialize_open_occurrences(series.id)
        await self._post_series_materialize(series.id)
        return series

    async def update_series(
        self, series_id: UUID, data: NightSeriesUpdate
    ) -> NightSeries:
        from app.services.night.age_policy import assert_series_age_update_allowed
        from app.services.night.series_locations import apply_series_room_tables
        from app.services.night.series_schedule_conflict import (
            SCHEDULE_LOCATION_FIELDS,
            find_conflicts_for_candidate,
            prune_obsolete_closures_for_series,
            raise_conflict_http,
        )

        series = await self._get_active_series(series_id)
        payload = data.model_dump(exclude_unset=True)
        if payload.get("starts_on") is None:
            payload.pop("starts_on", None)
        overlap_resolution = payload.pop("overlap_resolution", None)
        room_table_ids = payload.pop("room_table_ids", "__unset__")
        schedule_touch = bool(
            SCHEDULE_LOCATION_FIELDS.intersection(payload.keys())
            or room_table_ids != "__unset__"
        )
        if "frequency" in payload and payload["frequency"] is not None:
            payload["frequency"] = payload["frequency"].value

        conflicts: list[dict] = []
        candidate = None
        if schedule_touch:
            candidate = self._candidate_from_update(series, payload, room_table_ids)
            conflicts = await find_conflicts_for_candidate(self.db, candidate)
            if conflicts and overlap_resolution is None:
                raise_conflict_http(conflicts)

        new_min = payload.get("min_age", series.min_age)
        new_max = payload.get("max_age", series.max_age)
        if "min_age" in payload or "max_age" in payload:
            await assert_series_age_update_allowed(
                self.db, series, new_min=new_min, new_max=new_max
            )
        for key, value in payload.items():
            setattr(series, key, value)
        if room_table_ids != "__unset__":
            await apply_series_room_tables(self.db, series, room_table_ids)
        await self.db.flush()
        if schedule_touch:
            if conflicts and overlap_resolution is not None:
                await self._apply_overlap_resolution(
                    series, overlap_resolution, conflicts
                )
            tz_name = await self._get_org_timezone(series.organization_id)
            await prune_obsolete_closures_for_series(self.db, series, tz_name)
        await self.db.commit()
        await self.db.refresh(series)
        await self.materialize_open_occurrences(series.id)
        await self._post_series_materialize(series.id)
        return series

    async def _upcoming_occurrences(
        self, series_id: UUID, now_utc: datetime
    ) -> list[NightOccurrence]:
        result = await self.db.execute(
            select(NightOccurrence)
            .where(
                NightOccurrence.series_id == series_id,
                NightOccurrence.starts_at > now_utc,
            )
            .order_by(NightOccurrence.starts_at)
        )
        return list(result.scalars().all())

    async def _series_table_count(self, series_id: UUID) -> int:
        result = await self.db.execute(
            select(func.count())
            .select_from(NightTable)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .where(NightOccurrence.series_id == series_id)
        )
        return result.scalar_one()

    async def _live_tables(self, occurrence_ids: list[UUID]) -> list[NightTable]:
        if not occurrence_ids:
            return []
        result = await self.db.execute(
            select(NightTable).where(
                NightTable.occurrence_id.in_(occurrence_ids),
                NightTable.status.in_(
                    [NightTableStatus.DRAFT.value, NightTableStatus.PUBLISHED.value]
                ),
            )
        )
        return list(result.scalars().all())

    async def series_deletion_preview(
        self, series_id: UUID, now_utc: Optional[datetime] = None
    ) -> NightSeriesDeletionPreview:
        await self._get_active_series(series_id)
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        upcoming = await self._upcoming_occurrences(series_id, now_utc)
        tables = await self._live_tables([o.id for o in upcoming])
        booking_count = 0
        if tables:
            result = await self.db.execute(
                select(func.count())
                .select_from(NightBooking)
                .where(
                    NightBooking.night_table_id.in_([t.id for t in tables]),
                    NightBooking.status != NightBookingStatus.CANCELLED.value,
                )
            )
            booking_count = result.scalar_one()
        return NightSeriesDeletionPreview(
            permanent=await self._series_table_count(series_id) == 0,
            upcoming_table_count=len(tables),
            upcoming_booking_count=booking_count,
        )

    async def delete_series(
        self, series_id: UUID, now_utc: Optional[datetime] = None
    ) -> None:
        """Remove an unused series; otherwise cancel upcoming nights and hide it."""
        series = await self._get_active_series(series_id)
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        # Release the spots this series held or claimed against other series.
        await self.db.execute(
            delete(NightSeriesSpotClosure).where(
                or_(
                    NightSeriesSpotClosure.yielding_series_id == series_id,
                    NightSeriesSpotClosure.kept_series_id == series_id,
                )
            )
        )
        if await self._series_table_count(series_id) == 0:
            await self.db.execute(
                delete(NightSeries).where(NightSeries.id == series_id)
            )
            await self.db.commit()
            return

        series.deleted_at = now_utc
        upcoming = await self._upcoming_occurrences(series_id, now_utc)
        live_tables = await self._live_tables([o.id for o in upcoming])
        for occ in upcoming:
            table_count = await self.db.execute(
                select(func.count())
                .select_from(NightTable)
                .where(NightTable.occurrence_id == occ.id)
            )
            if table_count.scalar_one() == 0:
                await self.db.delete(occ)
            elif occ.status == NightOccurrenceStatus.SCHEDULED.value:
                await self.cancel_occurrence(occ.id)
        await self.db.commit()
        for table in live_tables:
            self._queue_email("series_cancelled_gm", table_id=str(table.id))

    async def list_series(
        self,
        organization_id: Optional[UUID] = None,
        organization_ids: Optional[set[UUID]] = None,
    ) -> list[NightSeries]:
        query = (
            select(NightSeries)
            .join(Organization, NightSeries.organization_id == Organization.id)
            .where(
                Organization.archived_at.is_(None),
                NightSeries.deleted_at.is_(None),
            )
            .order_by(NightSeries.name)
        )
        if organization_id is not None:
            query = query.where(NightSeries.organization_id == organization_id)
        elif organization_ids is not None:
            if not organization_ids:
                return []
            query = query.where(NightSeries.organization_id.in_(organization_ids))
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def list_public_organizers(self) -> list[Organization]:
        return await self.list_night_organizers(None)

    async def list_night_organizers(
        self, viewer: Optional[User]
    ) -> list[Organization]:
        """Public organisers plus private orgs the viewer belongs to."""
        membership_svc = OrganizationMembershipService(self.db)
        member_org_ids: set[UUID] = set()
        if viewer is not None:
            member_org_ids = await membership_svc.user_org_ids(viewer.id)

        query = (
            select(Organization)
            .join(NightSeries, NightSeries.organization_id == Organization.id)
            .where(
                Organization.archived_at.is_(None),
                NightSeries.deleted_at.is_(None),
            )
            .distinct()
            .order_by(Organization.name)
        )
        if viewer is None:
            return []
        if viewer.global_role != GlobalRole.SUPER_ADMIN:
            if not member_org_ids:
                return []
            query = query.where(Organization.id.in_(member_org_ids))
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def list_host_organizers(self, user: User) -> list[Organization]:
        membership_svc = OrganizationMembershipService(self.db)
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return []
        host_org_ids = await membership_svc.user_org_ids(user.id, HOST_ROLES)
        if not host_org_ids:
            return []
        result = await self.db.execute(
            select(Organization)
            .join(NightSeries, NightSeries.organization_id == Organization.id)
            .where(
                Organization.id.in_(host_org_ids),
                NightSeries.deleted_at.is_(None),
            )
            .distinct()
            .order_by(Organization.name)
        )
        return list(result.scalars().all())

    async def _admin_organization_ids(self, user: User) -> Optional[set[UUID]]:
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return None
        svc = OrganizationMembershipService(self.db)
        ids = await svc.user_org_ids(
            user.id, {OrganizationMembershipRole.ADMIN.value}
        )
        return ids

    async def _user_can_access_org_nights(
        self, user: Optional[User], organization_id: UUID
    ) -> bool:
        org = await self.db.get(Organization, organization_id)
        if org is None:
            return False
        svc = OrganizationMembershipService(self.db)
        return await svc.can_view_org_nights(user, org)

    async def cancel_occurrence(self, occurrence_id: UUID) -> NightOccurrence:
        occ = await self._get_occurrence(occurrence_id)
        now_utc = datetime.now(tz=ZoneInfo("UTC"))
        occ.status = NightOccurrenceStatus.CANCELLED.value
        occ.cancelled_at = now_utc
        tables = await self.db.execute(
            select(NightTable).where(
                NightTable.occurrence_id == occ.id,
                NightTable.status.in_(
                    [
                        NightTableStatus.DRAFT.value,
                        NightTableStatus.PUBLISHED.value,
                    ]
                ),
            )
        )
        email_booking_ids: list[str] = []
        for table in tables.scalars().all():
            old_table_status = table.status
            table.status_before_cancel = table.status
            table.cancel_cause = NightCancelCause.OCCURRENCE.value
            table.status = NightTableStatus.CANCELLED.value
            table.cancelled_at = now_utc
            active_bookings = await self.db.execute(
                select(NightBooking).where(
                    NightBooking.night_table_id == table.id,
                    NightBooking.status != NightBookingStatus.CANCELLED.value,
                )
            )
            for booking in active_bookings.scalars().all():
                email_booking_ids.append(str(booking.id))
                prior = booking.status
                booking.status_before_cancel = booking.status
                booking.cancel_cause = NightCancelCause.OCCURRENCE.value
                booking.status = NightBookingStatus.CANCELLED.value
                await self._audit_booking(
                    action="booking.cancelled",
                    booking=booking,
                    table=table,
                    actor_id=None,
                    cancel_cause=NightCancelCause.OCCURRENCE.value,
                    old_status=prior,
                    new_status=NightBookingStatus.CANCELLED.value,
                )
            await self._audit_table_status(
                table,
                old_table_status,
                table.status,
                actor_id=None,
            )
        await self.db.commit()
        for bid in email_booking_ids:
            self._queue_email("occurrence_cancelled", booking_id=bid)
        return await self._get_occurrence(occurrence_id)

    async def restore_occurrence(self, occurrence_id: UUID) -> dict:
        from app.services.night.resource_block_service import NightResourceBlockService

        occ = await self._get_occurrence(occurrence_id)
        if occ.status != NightOccurrenceStatus.CANCELLED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This night is not cancelled",
            )
        await self._get_active_series(occ.series_id)
        block_svc = NightResourceBlockService(self.db)
        restored_booking_ids: list[str] = []
        skipped_table_ids: list[str] = []
        tables = await self.db.execute(
            select(NightTable).where(
                NightTable.occurrence_id == occ.id,
                NightTable.cancel_cause == NightCancelCause.OCCURRENCE.value,
            )
        )
        for table in tables.scalars().all():
            if table.room_table_id and await block_svc.is_room_table_blocked(
                occ.id, table.room_table_id
            ):
                skipped_table_ids.append(str(table.id))
                continue
            if table.status_before_cancel:
                table.status = table.status_before_cancel
            else:
                table.status = NightTableStatus.DRAFT.value
            table.cancelled_at = None
            table.status_before_cancel = None
            table.cancel_cause = None
            bookings = await self.db.execute(
                select(NightBooking).where(
                    NightBooking.night_table_id == table.id,
                    NightBooking.cancel_cause == NightCancelCause.OCCURRENCE.value,
                )
            )
            for booking in bookings.scalars().all():
                if booking.status_before_cancel:
                    booking.status = booking.status_before_cancel
                else:
                    booking.status = NightBookingStatus.CANCELLED.value
                booking.status_before_cancel = None
                booking.cancel_cause = None
                if booking.status != NightBookingStatus.CANCELLED.value:
                    restored_booking_ids.append(str(booking.id))
        occ.status = NightOccurrenceStatus.SCHEDULED.value
        await self.db.commit()
        for bid in restored_booking_ids:
            self._queue_email("booking_confirmed", booking_id=bid)
        return {
            "occurrence_id": str(occurrence_id),
            "skipped_table_ids": skipped_table_ids,
            "restored_booking_count": len(restored_booking_ids),
        }

    async def list_series_occurrences_admin(
        self, series_id: UUID, now_utc: Optional[datetime] = None
    ) -> list[tuple[NightOccurrence, bool]]:
        series = await self._get_active_series(series_id)
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.materialize_open_occurrences(series.id, now_utc=now_utc)
        tz_name = await self._get_org_timezone(series.organization_id)
        planning_dates = self.open_local_dates_for_series(
            series, ADMIN_PLANNING_OCCURRENCES, now_utc, tz_name
        )
        tz = ZoneInfo(tz_name)
        result = await self.db.execute(
            select(NightOccurrence)
            .where(NightOccurrence.series_id == series_id)
            .order_by(NightOccurrence.starts_at)
        )
        rows: list[tuple[NightOccurrence, bool]] = []
        for occ in result.scalars().all():
            occ_date = occ.starts_at.astimezone(tz).date()
            # Nights kept from before a later start date stay manageable.
            if occ_date not in planning_dates and occ_date >= series.starts_on:
                continue
            if occ.starts_at <= now_utc:
                continue
            bookable = self.is_occurrence_player_visible(
                series, occ, now_utc, tz_name
            )
            rows.append((occ, bookable))
        return rows

    # ------------------------------------------------------------------ window
    def _series_visible_count(self, series: NightSeries) -> int:
        return max(1, min(4, series.visible_occurrence_count or 1))

    def is_occurrence_player_visible(
        self,
        series: NightSeries,
        occurrence: NightOccurrence,
        now_utc: datetime,
        tz_name: str,
    ) -> bool:
        from app.domain.shared.entity import NightOccurrencePlayerVisibility

        if occurrence.status != NightOccurrenceStatus.SCHEDULED.value:
            return False
        if occurrence.starts_at <= now_utc:
            return False
        visibility = (
            occurrence.player_visibility
            or NightOccurrencePlayerVisibility.AUTO.value
        )
        if visibility == NightOccurrencePlayerVisibility.HIDDEN.value:
            return False
        if visibility == NightOccurrencePlayerVisibility.OPEN.value:
            return True
        # Empty nights before the start date are dropped, so one that remains
        # has tables and must stay reachable.
        local_date = occurrence.starts_at.astimezone(ZoneInfo(tz_name)).date()
        if series.starts_on and local_date < series.starts_on:
            if series.frequency != NightSeriesFrequency.ONCE.value:
                return True
        horizon = self._series_visible_count(series)
        open_dates = self.open_local_dates_for_series(
            series, horizon, now_utc, tz_name
        )
        return self.is_occurrence_in_window(
            series, occurrence, now_utc, tz_name, open_dates
        )

    async def set_occurrence_player_visibility(
        self, occurrence_id: UUID, visibility: str
    ) -> NightOccurrence:
        from app.domain.shared.entity import NightOccurrencePlayerVisibility

        allowed = {e.value for e in NightOccurrencePlayerVisibility}
        if visibility not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid player_visibility",
            )
        occ = await self._get_occurrence(occurrence_id)
        occ.player_visibility = visibility
        await self.db.commit()
        await self.db.refresh(occ)
        return occ

    def open_local_dates_for_series(
        self,
        series: NightSeries,
        horizon: int,
        now_utc: datetime,
        tz_name: str,
    ) -> set:
        tz = ZoneInfo(tz_name)
        today = now_utc.astimezone(tz).date()
        now_local = now_utc.astimezone(tz)
        dates = next_open_occurrence_local_dates(
            series, today, horizon, now_local=now_local
        )
        return set(dates)

    def is_occurrence_in_window(
        self,
        series: NightSeries,
        occurrence: NightOccurrence,
        now_utc: datetime,
        tz_name: str,
        open_dates: set,
    ) -> bool:
        if occurrence.status != NightOccurrenceStatus.SCHEDULED.value:
            return False
        if occurrence.starts_at <= now_utc:
            return False
        tz = ZoneInfo(tz_name)
        occ_date = occurrence.starts_at.astimezone(tz).date()
        return occ_date in open_dates

    async def is_proposal_allowed(
        self,
        series: NightSeries,
        occurrence: NightOccurrence,
        now_utc: datetime,
        tz_name: str,
    ) -> None:
        if occurrence.status != NightOccurrenceStatus.SCHEDULED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This night is not available",
            )
        if not self.is_occurrence_player_visible(
            series, occurrence, now_utc, tz_name
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This night is outside the booking window",
            )
        if occurrence.starts_at <= now_utc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This night has already started",
            )

    async def materialize_open_occurrences(
        self, series_id: UUID, now_utc: Optional[datetime] = None
    ) -> list[NightOccurrence]:
        series = await self._get_series(series_id)
        if series.deleted_at is not None:
            return []
        tz_name = await self._get_org_timezone(series.organization_id)
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        planning_dates = self.open_local_dates_for_series(
            series, ADMIN_PLANNING_OCCURRENCES, now_utc, tz_name
        )

        created: list[NightOccurrence] = []
        for local_date in sorted(planning_dates):
            starts_at, ends_at = occurrence_bounds_for_date(
                tz_name,
                local_date,
                series.local_start_time,
                series.local_end_time,
            )
            if starts_at <= now_utc:
                continue
            existing = await self.db.execute(
                select(NightOccurrence).where(
                    NightOccurrence.series_id == series.id,
                    NightOccurrence.starts_at == starts_at,
                )
            )
            occ = existing.scalar_one_or_none()
            if occ is None:
                occ = NightOccurrence(
                    series_id=series.id,
                    starts_at=starts_at,
                    ends_at=ends_at,
                    status=NightOccurrenceStatus.SCHEDULED.value,
                )
                self.db.add(occ)
                created.append(occ)
        await self._drop_empty_occurrences_outside_planning(
            series, planning_dates, tz_name
        )
        await self.db.commit()
        return created

    async def _drop_empty_occurrences_outside_planning(
        self,
        series: NightSeries,
        planning_dates: set,
        tz_name: str,
    ) -> None:
        """Remove scheduled nights outside the admin planning window that have no tables."""
        result = await self.db.execute(
            select(NightOccurrence).where(
                NightOccurrence.series_id == series.id,
                NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
            )
        )
        tz = ZoneInfo(tz_name)
        for occ in result.scalars().all():
            occ_date = occ.starts_at.astimezone(tz).date()
            if occ_date in planning_dates:
                continue
            table_count = await self.db.execute(
                select(func.count())
                .select_from(NightTable)
                .where(NightTable.occurrence_id == occ.id)
            )
            if table_count.scalar_one() == 0:
                await self.db.delete(occ)

    async def run_archive_sweep(self, now_utc: Optional[datetime] = None) -> int:
        """Move eligible tables to ARCHIVED. Returns number of rows updated."""
        from app.services.night.gm_credit_sweep import award_due_session_credits
        from app.services.night.session_close_sweep import reconcile_session_close_status

        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await reconcile_session_close_status(
            self.db, now_utc=now_utc, commit=True
        )
        await award_due_session_credits(self.db)
        cancel_cutoff = now_utc - timedelta(days=7)

        archived = 0
        result = await self.db.execute(
            select(NightTable).where(
                NightTable.status.in_(
                    [
                        NightTableStatus.PUBLISHED.value,
                        NightTableStatus.SESSION_COMPLETED.value,
                        NightTableStatus.COMPLETED.value,
                        NightTableStatus.CANCELLED.value,
                    ]
                )
            )
        )
        org_tz_cache: dict[UUID, str] = {}
        for table in result.scalars().all():
            if table.status == NightTableStatus.SESSION_COMPLETED.value:
                continue
            if table.status == NightTableStatus.CANCELLED.value:
                if table.cancelled_at and table.cancelled_at <= cancel_cutoff:
                    table.status = NightTableStatus.ARCHIVED.value
                    archived += 1
                continue
            if table.occurrence_id is None:
                continue
            occ = await self._load_occurrence(table.occurrence_id)
            org_id = occ.series.organization_id
            if await OrganizationMembershipService(self.db).is_archived(org_id):
                continue
            if org_id not in org_tz_cache:
                org_tz_cache[org_id] = await self._get_org_timezone(org_id)
            tz_name = org_tz_cache[org_id]
            week_start_date = org_week_start(now_utc, tz_name).date()
            if occurrence_local_date(occ.starts_at, tz_name) < week_start_date:
                table.status = NightTableStatus.ARCHIVED.value
                archived += 1
        if archived:
            await self.db.commit()
        return archived

    async def release_expired_draft_room_holds(
        self, now_utc: Optional[datetime] = None
    ) -> int:
        """Clear room_table_id on drafts whose hold has expired. Returns rows updated."""
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        result = await self.db.execute(
            select(NightTable, NightOccurrence)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .where(
                NightTable.status == NightTableStatus.DRAFT.value,
                NightTable.room_table_id.isnot(None),
            )
        )
        released = 0
        for table, occ in result.all():
            reserved_at = table.room_table_reserved_at
            if reserved_at is None:
                reserved_at = table.updated_at or now_utc
            if not draft_hold_active(occ.starts_at, reserved_at, now_utc):
                table.room_table_id = None
                table.room_table_reserved_at = None
                released += 1
        if released:
            await self.db.commit()
        return released

    async def list_open_occurrences(
        self,
        organization_id: Optional[UUID] = None,
        viewer: Optional[User] = None,
        now_utc: Optional[datetime] = None,
    ) -> list[NightOccurrence]:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.run_archive_sweep(now_utc)
        visible_orgs = {
            org.id for org in await self.list_night_organizers(viewer)
        }
        if organization_id is not None:
            if organization_id not in visible_orgs:
                return []
            visible_orgs = {organization_id}

        series_list = await self.list_series(
            organization_id=organization_id if organization_id else None
        )
        if not organization_id:
            series_list = [
                s for s in series_list if s.organization_id in visible_orgs
            ]

        all_occ: list[NightOccurrence] = []
        org_tz = await self._org_timezones(
            {s.organization_id for s in series_list}
        )
        for series in series_list:
            await self.materialize_open_occurrences(series.id, now_utc=now_utc)
        result = await self.db.execute(
            select(NightOccurrence)
            .options(selectinload(NightOccurrence.series))
            .where(NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value)
            .order_by(NightOccurrence.starts_at)
        )
        for occ in result.scalars().all():
            if occ.series.organization_id not in visible_orgs:
                continue
            if organization_id and occ.series.organization_id != organization_id:
                continue
            tz_name = org_tz.get(occ.series.organization_id, "Europe/Amsterdam")
            if self.is_occurrence_player_visible(
                occ.series, occ, now_utc, tz_name
            ):
                all_occ.append(occ)
        return all_occ

    @staticmethod
    def _description_excerpt(
        html: Optional[str], max_len: int = 120
    ) -> Optional[str]:
        if not html or not html.strip():
            return None
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            return None
        if len(text) <= max_len:
            return text
        return text[: max_len - 1].rstrip() + "…"

    async def _home_preview_tables_for_org(
        self,
        org: Organization,
        *,
        now_utc: datetime,
        limit: int = 6,
    ) -> list[HomePreviewTableRead]:
        series_list = await self.list_series(organization_id=org.id)
        if not series_list:
            return []
        org_tz = await self._org_timezones({org.id})
        tz_name = org_tz.get(org.id, "Europe/Amsterdam")
        for series in series_list:
            await self.materialize_open_occurrences(series.id, now_utc=now_utc)
        occ_result = await self.db.execute(
            select(NightOccurrence)
            .options(selectinload(NightOccurrence.series))
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .where(
                NightSeries.organization_id == org.id,
                NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
                NightOccurrence.starts_at > now_utc,
            )
            .order_by(NightOccurrence.starts_at)
        )
        visible_occ_ids: list[UUID] = []
        for occ in occ_result.scalars().all():
            if self.is_occurrence_player_visible(
                occ.series, occ, now_utc, tz_name
            ):
                visible_occ_ids.append(occ.id)
        if not visible_occ_ids:
            return []
        tbl_result = await self.db.execute(
            select(NightTable, NightOccurrence, GameSystem)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .outerjoin(GameSystem, NightTable.game_system_id == GameSystem.id)
            .where(
                NightTable.occurrence_id.in_(visible_occ_ids),
                NightTable.status == NightTableStatus.PUBLISHED.value,
            )
            .order_by(NightOccurrence.starts_at, NightTable.title)
            .limit(limit)
        )
        rows: list[HomePreviewTableRead] = []
        for table, occ, system in tbl_result.all():
            confirmed, _ = await self.booking_counts(table.id)
            venue_path = await self.venue_path_for_room_table(table.room_table_id)
            rows.append(
                HomePreviewTableRead(
                    id=table.id,
                    title=table.title,
                    game_system_name=system.name if system else None,
                    cover_image_url=resolve_cover_image_url(table, system),
                    min_age=table.min_age,
                    min_players=table.min_players,
                    max_players=table.max_players,
                    confirmed_count=confirmed,
                    occurrence_starts_at=occ.starts_at,
                    occurrence_ends_at=occ.ends_at,
                    venue_path=venue_path,
                    description_excerpt=self._description_excerpt(table.description),
                )
            )
        return rows

    async def list_home_preview(
        self,
        viewer: Optional[User],
        organization_id: Optional[UUID] = None,
        *,
        now_utc: Optional[datetime] = None,
        tables_per_org: int = 6,
    ) -> list[HomePreviewOrgRowRead]:
        """Organisation rows with published table teasers for the global homepage."""
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.run_archive_sweep(now_utc)
        membership_svc = OrganizationMembershipService(self.db)
        orgs: list[Organization]
        if organization_id is not None:
            org = await self.db.get(Organization, organization_id)
            if org is None or org.archived_at is not None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Organization not found",
                )
            if not org.is_public:
                if viewer is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Organization not found",
                    )
                if viewer.global_role != GlobalRole.SUPER_ADMIN:
                    member_ids = await membership_svc.user_org_ids(viewer.id)
                    if organization_id not in member_ids:
                        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND,
                            detail="Organization not found",
                        )
            orgs = [org]
        else:
            result = await self.db.execute(
                select(Organization)
                .where(
                    Organization.is_public.is_(True),
                    Organization.archived_at.is_(None),
                )
                .order_by(Organization.name)
            )
            orgs = list(result.scalars().all())

        out: list[HomePreviewOrgRowRead] = []
        for org in orgs:
            tables = await self._home_preview_tables_for_org(
                org, now_utc=now_utc, limit=tables_per_org
            )
            out.append(
                HomePreviewOrgRowRead(
                    id=org.id,
                    name=org.name,
                    slug=org.slug,
                    icon_url=icon_url_for_media_id(org.icon_media_id),
                    timezone=org.timezone,
                    tables=tables,
                )
            )
        return out

    # ------------------------------------------------------------------ systems
    async def search_game_systems(self, q: str, limit: int = 20) -> list[GameSystem]:
        if not q.strip():
            result = await self.db.execute(
                select(GameSystem).order_by(GameSystem.name).limit(limit)
            )
            return list(result.scalars().all())
        pattern = f"%{q.strip()}%"
        result = await self.db.execute(
            select(GameSystem)
            .where(GameSystem.name.ilike(pattern))
            .order_by(GameSystem.name)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_or_create_game_system(self, data: GameSystemCreate) -> GameSystem:
        normalized = normalize_game_system_name(data.name)
        if not normalized:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid system name",
            )
        existing = await self.db.execute(
            select(GameSystem).where(GameSystem.normalized_name == normalized)
        )
        found = existing.scalar_one_or_none()
        if found:
            return found
        alias = await self.db.execute(
            select(GameSystemAlias).where(GameSystemAlias.normalized_alias == normalized)
        )
        alias_row = alias.scalar_one_or_none()
        if alias_row:
            return await self._get_game_system(alias_row.game_system_id)
        system = GameSystem(name=data.name.strip(), normalized_name=normalized)
        self.db.add(system)
        try:
            await self.db.commit()
            await self.db.refresh(system)
            return system
        except IntegrityError:
            await self.db.rollback()
            retry = await self.db.execute(
                select(GameSystem).where(GameSystem.normalized_name == normalized)
            )
            found = retry.scalar_one_or_none()
            if found:
                return found
            raise

    async def merge_game_systems(self, data: GameSystemMergeRequest) -> GameSystem:
        if data.source_id == data.target_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source and target must differ",
            )
        source = await self._get_game_system(data.source_id)
        target = await self._get_game_system(data.target_id)
        await self.db.execute(
            update(NightTable)
            .where(NightTable.game_system_id == source.id)
            .values(game_system_id=target.id)
        )
        aliases = await self.db.execute(
            select(GameSystemAlias).where(GameSystemAlias.game_system_id == source.id)
        )
        for row in aliases.scalars().all():
            row.game_system_id = target.id
        source_norm = source.normalized_name
        existing_alias = await self.db.execute(
            select(GameSystemAlias).where(
                GameSystemAlias.normalized_alias == source_norm
            )
        )
        if not existing_alias.scalar_one_or_none():
            self.db.add(
                GameSystemAlias(
                    game_system_id=target.id, normalized_alias=source_norm
                )
            )
        from app.services.game_system_image_proposal_service import (
            GameSystemImageProposalService,
        )

        proposal_svc = GameSystemImageProposalService(self.db)
        await proposal_svc.merge_on_game_system_merge(source, target)
        await self.db.delete(source)
        await self.db.commit()
        await self.db.refresh(target)
        return target

    async def list_game_systems_admin(self) -> list[GameSystem]:
        result = await self.db.execute(
            select(GameSystem).order_by(GameSystem.name)
        )
        return list(result.scalars().all())

    # ------------------------------------------------------------------ tables
    async def _validate_table_location(
        self,
        occurrence_id: UUID,
        room_table_id: UUID,
        exclude_table_id: Optional[UUID] = None,
        now_utc: Optional[datetime] = None,
    ) -> tuple[NightOccurrence, NightSeries]:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.release_expired_draft_room_holds(now_utc)
        occ = await self._get_occurrence(occurrence_id)
        series = await self._get_series(occ.series_id)
        table_org = await self._room_table_organization_id(room_table_id)
        if table_org != series.organization_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table belongs to another organisation",
            )
        from app.services.night.series_locations import (
            assert_room_table_allowed_for_series,
        )

        await assert_room_table_allowed_for_series(
            self.db, series, room_table_id
        )
        taken_q = select(NightTable).where(
            NightTable.occurrence_id == occurrence_id,
            NightTable.room_table_id == room_table_id,
            or_(
                NightTable.status == NightTableStatus.PUBLISHED.value,
                NightTable.status == NightTableStatus.DRAFT.value,
            ),
        )
        if exclude_table_id:
            taken_q = taken_q.where(NightTable.id != exclude_table_id)
        taken = await self.db.execute(taken_q)
        if taken.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table is already taken for this night",
            )
        from app.services.night.resource_block_service import NightResourceBlockService

        if await NightResourceBlockService(self.db).is_room_table_blocked(
            occurrence_id, room_table_id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This spot is closed for this night",
            )
        return occ, series

    async def suggest_table(
        self, data: NightTableCreate, user: User, now_utc: Optional[datetime] = None
    ) -> NightTable:
        """Publish a table (backward-compatible helper for tests and callers)."""
        payload = data.model_copy(update={"publish": True})
        return await self.create_table(payload, user, now_utc)

    async def _assert_user_may_manage_org_table(
        self, user: User, table: NightTable
    ) -> None:
        org_id = await self._table_organization_id(table)
        if org_id is None:
            return
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return
        admin_org_ids = await self._admin_organization_ids(user)
        if admin_org_ids is not None and org_id in admin_org_ids:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot manage this table",
        )

    async def create_table(
        self, data: NightTableCreate, user: User, now_utc: Optional[datetime] = None
    ) -> NightTable:
        from app.api.deps.night_permissions import assert_can_create_night_table
        from app.services.night.draft_roster import (
            assert_user_may_host_sessions,
            roster_ids_to_json,
            validate_draft_roster_user_ids,
        )

        assert_user_may_host_sessions(user)
        await assert_can_create_night_table(
            user, self.db, data.occurrence_id
        )
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.release_expired_draft_room_holds(now_utc)

        system_id: Optional[UUID] = None
        if data.game_system_name:
            system = await self.get_or_create_game_system(
                GameSystemCreate(name=data.game_system_name)
            )
            system_id = system.id

        if data.publish:
            if data.occurrence_id is None or data.room_table_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Publishing requires occurrence and table",
                )
            occ, series = await self._validate_table_location(
                data.occurrence_id, data.room_table_id, now_utc=now_utc
            )
            tz_name = await self._get_org_timezone(series.organization_id)
            await self.is_proposal_allowed(series, occ, now_utc, tz_name)
            overlap = await self._gm_occurrence_overlap(
                user.id, occ.starts_at, occ.ends_at
            )
            if overlap:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="gm_schedule_overlap",
                )
            if data.language not in ("nl", "en"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Language must be nl or en",
                )
            status_value = NightTableStatus.PUBLISHED.value
        else:
            occ = None
            if data.occurrence_id and data.room_table_id:
                occ, series = await self._validate_table_location(
                    data.occurrence_id, data.room_table_id, now_utc=now_utc
                )
                if data.language and data.language not in ("nl", "en"):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Language must be nl or en",
                    )
            status_value = NightTableStatus.DRAFT.value

        room_reserved_at = (
            now_utc if data.room_table_id is not None else None
        )
        roster_json: list[str] = []
        if data.draft_roster_user_ids and not data.publish:
            if data.occurrence_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="occurrence_id required for draft roster",
                )
            occ = await self._get_occurrence(data.occurrence_id)
            if occ.starts_at <= now_utc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="occurrence must be in the future",
                )
            series = await self._get_series(occ.series_id)
            validated = await validate_draft_roster_user_ids(
                self.db,
                organization_id=series.organization_id,
                host_user_id=user.id,
                min_age=data.min_age,
                max_age=data.max_age,
                user_ids=data.draft_roster_user_ids,
            )
            roster_json = roster_ids_to_json(validated)
        if data.occurrence_id:
            occ_for_age = await self._get_occurrence(data.occurrence_id)
            series_for_age = await self._get_series(occ_for_age.series_id)
            from app.services.night.age_policy import validate_table_age_against_series

            validate_table_age_against_series(
                series_for_age,
                min_age=data.min_age,
                max_age=data.max_age,
            )
        from app.services.night.venue_capacity import assert_session_max_players_within_venue

        await assert_session_max_players_within_venue(
            self.db,
            room_table_id=data.room_table_id,
            max_players=data.max_players,
        )
        published_at = now_utc if data.publish else None
        table = NightTable(
            occurrence_id=data.occurrence_id,
            room_table_id=data.room_table_id,
            room_table_reserved_at=room_reserved_at,
            game_system_id=system_id,
            created_by_user_id=user.id,
            title=data.title,
            description=sanitize_night_table_description(data.description),
            language=data.language,
            min_age=data.min_age,
            max_age=data.max_age,
            min_players=data.min_players,
            max_players=data.max_players,
            max_waitlist=data.max_waitlist,
            status=status_value,
            published_at=published_at,
            draft_roster_user_ids=roster_json,
        )
        self.db.add(table)
        try:
            await self.db.commit()
            await self.db.refresh(table)
            return table
        except IntegrityError:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table is already taken for this night",
            )

    async def _materialize_draft_roster(
        self,
        table: NightTable,
        occ: NightOccurrence,
        *,
        now_utc: Optional[datetime] = None,
    ) -> None:
        from app.services.night.draft_roster import (
            roster_ids_from_json,
            roster_ids_to_json,
            validate_draft_roster_user_ids,
        )

        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        user_ids = roster_ids_from_json(table.draft_roster_user_ids)
        if not user_ids:
            return
        if table.max_players is not None and len(user_ids) > table.max_players:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="draft_roster_exceeds_max_players",
            )
        series = await self._get_series(occ.series_id)
        validated = await validate_draft_roster_user_ids(
            self.db,
            organization_id=series.organization_id,
            host_user_id=table.created_by_user_id,
            min_age=table.min_age,
            user_ids=user_ids,
        )
        from app.domain.user.entity import User

        for uid in validated:
            overlap = await self._player_time_overlap(
                uid, occ.starts_at, occ.ends_at, exclude_table_id=table.id
            )
            if overlap:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="draft_roster_overlap",
                )
            player = await self.db.get(User, uid)
            if player is None:
                continue
            if table.min_age is not None:
                age = player.get_age()
                if age is None or age < table.min_age:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="draft_roster_age",
                    )
            existing = await self.db.execute(
                select(NightBooking).where(
                    NightBooking.night_table_id == table.id,
                    NightBooking.user_id == uid,
                    NightBooking.status != NightBookingStatus.CANCELLED.value,
                )
            )
            if existing.scalar_one_or_none():
                continue
            booking = NightBooking(
                night_table_id=table.id,
                user_id=uid,
                status=NightBookingStatus.CONFIRMED.value,
                paid=False,
            )
            self.db.add(booking)
            await self.db.flush()
            self._queue_email("booking_confirmed", booking_id=str(booking.id))
        table.draft_roster_user_ids = roster_ids_to_json([])
        await self._sync_last_full_at(table.id)

    async def copy_table_from_history(
        self,
        source_table_id: UUID,
        occurrence_id: UUID,
        user_ids: list[UUID],
        host: User,
        now_utc: Optional[datetime] = None,
    ) -> NightTable:
        from app.api.deps.night_permissions import assert_can_host_tables_for_org
        from app.services.night.draft_roster import (
            assert_user_may_host_sessions,
            roster_ids_to_json,
            validate_draft_roster_user_ids,
        )

        assert_user_may_host_sessions(host)
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.run_archive_sweep(now_utc)
        source = await self._get_night_table(source_table_id)
        if source.created_by_user_id != host.id:
            raise HTTPException(status_code=404, detail="Night table not found")
        if not source.occurrence_id:
            raise HTTPException(status_code=404, detail="Night table not found")
        src_occ = await self._get_occurrence(source.occurrence_id)
        if src_occ.ends_at >= now_utc:
            raise HTTPException(status_code=404, detail="Night table not found")

        target_occ = await self._get_occurrence(occurrence_id)
        if target_occ.starts_at <= now_utc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="occurrence must be in the future",
            )
        if target_occ.status != NightOccurrenceStatus.SCHEDULED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="occurrence not open",
            )
        src_series = await self._get_series(src_occ.series_id)
        target_series = await self._get_series(target_occ.series_id)
        if src_series.organization_id != target_series.organization_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="occurrence belongs to another organisation",
            )
        await assert_can_host_tables_for_org(
            host, target_series.organization_id, self.db
        )
        from app.services.night.age_policy import resolve_session_ages_for_series_copy

        copy_min, copy_max = resolve_session_ages_for_series_copy(
            target_series,
            min_age=source.min_age,
            max_age=source.max_age,
        )
        roster = await validate_draft_roster_user_ids(
            self.db,
            organization_id=target_series.organization_id,
            host_user_id=host.id,
            min_age=copy_min,
            max_age=copy_max,
            user_ids=user_ids,
        )
        table = NightTable(
            occurrence_id=occurrence_id,
            room_table_id=None,
            room_table_reserved_at=None,
            game_system_id=source.game_system_id,
            created_by_user_id=host.id,
            title=source.title,
            description=source.description,
            language=source.language,
            min_age=copy_min,
            max_age=copy_max,
            min_players=source.min_players,
            max_players=source.max_players,
            max_waitlist=source.max_waitlist,
            status=NightTableStatus.DRAFT.value,
            draft_roster_user_ids=roster_ids_to_json(roster),
        )
        self.db.add(table)
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def admin_remove_booking(
        self, booking_id: UUID, user: User, now_utc: Optional[datetime] = None
    ) -> NightBooking:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        result = await self.db.execute(
            select(NightBooking).where(NightBooking.id == booking_id)
        )
        booking = result.scalar_one_or_none()
        if booking is None:
            raise HTTPException(status_code=404, detail="Booking not found")
        table = await self._get_night_table(booking.night_table_id)
        if table.status != NightTableStatus.PUBLISHED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only published tables allow admin removal",
            )
        if not table.occurrence_id:
            raise HTTPException(status_code=409, detail="Table has no occurrence")
        occ = await self._get_occurrence(table.occurrence_id)
        if occ.starts_at <= now_utc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="session_has_started",
            )
        await self._assert_user_may_manage_org_table(user, table)
        if booking.status == NightBookingStatus.CANCELLED.value:
            return booking
        was_confirmed = booking.status == NightBookingStatus.CONFIRMED.value
        table_id = booking.night_table_id
        old_booking_status = booking.status
        booking.status = NightBookingStatus.CANCELLED.value
        await self.db.flush()
        promoted_id: Optional[UUID] = None
        if was_confirmed:
            promoted_id = await self._promote_waitlist(table_id)
        await self._audit_booking(
            action="booking.removed",
            booking=booking,
            table=table,
            actor_id=user.id,
            old_status=old_booking_status,
            new_status=NightBookingStatus.CANCELLED.value,
        )
        await self.db.commit()
        await self.db.refresh(booking)
        if was_confirmed:
            self._queue_email("booking_cancelled_gm", booking_id=str(booking.id))
        if promoted_id:
            self._queue_email("booking_promoted", booking_id=str(promoted_id))
            self._queue_email("booking_promoted_gm", booking_id=str(promoted_id))
        return booking

    async def publish_table(
        self,
        night_table_id: UUID,
        user: User,
        now_utc: Optional[datetime] = None,
        *,
        admin_publish: bool = False,
    ) -> NightTable:
        from app.api.deps.night_permissions import assert_can_host_tables_for_org

        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.release_expired_draft_room_holds(now_utc)
        table = await self._get_night_table(night_table_id)
        if admin_publish:
            await self._assert_admin_may_manage_table(user, table)
        else:
            await assert_can_edit_night_table(user, table, self.db)
        if table.status != NightTableStatus.DRAFT.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only draft tables can be published",
            )
        missing = []
        if not table.occurrence_id:
            missing.append("occurrence")
        if not table.room_table_id:
            missing.append("table")
        if not table.game_system_id:
            missing.append("game system")
        if not table.language:
            missing.append("language")
        if table.max_players is None:
            missing.append("max players")
        if missing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Complete before publishing: {', '.join(missing)}",
            )
        occ = await self._get_occurrence(table.occurrence_id)
        series = await self._get_series(occ.series_id)
        if not admin_publish:
            await assert_can_host_tables_for_org(
                user, series.organization_id, self.db
            )
        occ, series = await self._validate_table_location(
            table.occurrence_id,
            table.room_table_id,
            exclude_table_id=table.id,
            now_utc=now_utc,
        )
        tz_name = await self._get_org_timezone(series.organization_id)
        if not admin_publish:
            await self.is_proposal_allowed(series, occ, now_utc, tz_name)
        from app.services.night.age_policy import validate_table_age_against_series

        validate_table_age_against_series(
            series,
            min_age=table.min_age,
            max_age=table.max_age,
        )
        host_id = table.created_by_user_id if admin_publish else user.id
        overlap = await self._gm_occurrence_overlap(
            host_id, occ.starts_at, occ.ends_at, exclude_table_id=table.id
        )
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="gm_schedule_overlap",
            )
        await self._materialize_draft_roster(table, occ, now_utc=now_utc)
        old_status = table.status
        table.status = NightTableStatus.PUBLISHED.value
        table.published_at = now_utc
        table.room_table_reserved_at = None
        await self._audit_table_status(
            table, old_status, table.status, user.id if admin_publish else user.id
        )
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def update_table(
        self,
        night_table_id: UUID,
        user: User,
        data: NightTableUpdate,
        now_utc: Optional[datetime] = None,
    ) -> NightTable:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.release_expired_draft_room_holds(now_utc)
        table = await self._get_night_table(night_table_id)
        await assert_can_edit_night_table(user, table, self.db)
        if table.status not in (
            NightTableStatus.DRAFT.value,
            NightTableStatus.PUBLISHED.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table can no longer be edited",
            )

        payload = data.model_dump(exclude_unset=True)
        room_table_in_payload = "room_table_id" in payload
        new_occ_id = payload.pop("occurrence_id", None)
        new_room_id = payload.pop("room_table_id", None)
        roster_payload = payload.pop("draft_roster_user_ids", None)
        previous_room_id = table.room_table_id
        if new_occ_id is not None:
            table.occurrence_id = new_occ_id
        if new_room_id is not None:
            table.room_table_id = new_room_id
            if new_room_id != previous_room_id:
                table.room_table_reserved_at = now_utc
        elif room_table_in_payload:
            table.room_table_id = None
            table.room_table_reserved_at = None
        if table.occurrence_id and table.room_table_id:
            occ, series = await self._validate_table_location(
                table.occurrence_id,
                table.room_table_id,
                exclude_table_id=table.id,
                now_utc=now_utc,
            )
            from app.api.deps.night_permissions import assert_can_host_tables_for_org

            await assert_can_host_tables_for_org(
                user, series.organization_id, self.db
            )
            if table.status == NightTableStatus.PUBLISHED.value:
                tz_name = await self._get_org_timezone(series.organization_id)
                await self.is_proposal_allowed(series, occ, now_utc, tz_name)

        if "game_system_name" in payload:
            system = await self.get_or_create_game_system(
                GameSystemCreate(name=payload.pop("game_system_name"))
            )
            table.game_system_id = system.id
        if "description" in payload:
            payload["description"] = sanitize_night_table_description(
                payload["description"]
            )
        if "max_players" in payload and payload["max_players"] is not None:
            confirmed, _ = await self.booking_counts(table.id)
            if payload["max_players"] < confirmed:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Max players cannot be below current confirmed bookings",
                )
        effective_min = payload.get("min_players", table.min_players)
        effective_max = payload.get("max_players", table.max_players)
        if (
            effective_min is not None
            and effective_max is not None
            and effective_min > effective_max
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="min_players cannot exceed max_players",
            )
        effective_min_age = payload.get("min_age", table.min_age)
        effective_max_age = payload.get("max_age", table.max_age)
        if table.occurrence_id:
            occ_age = await self._get_occurrence(table.occurrence_id)
            series_age = await self._get_series(occ_age.series_id)
            from app.services.night.age_policy import validate_table_age_against_series

            validate_table_age_against_series(
                series_age,
                min_age=effective_min_age,
                max_age=effective_max_age,
            )
        from app.services.night.venue_capacity import assert_session_max_players_within_venue

        effective_max_players = payload.get("max_players", table.max_players)
        await assert_session_max_players_within_venue(
            self.db,
            room_table_id=table.room_table_id,
            max_players=effective_max_players,
        )
        if "language" in payload and payload["language"] not in ("nl", "en"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Language must be nl or en",
            )
        if roster_payload is not None:
            if table.status != NightTableStatus.DRAFT.value:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Roster can only be edited on draft tables",
                )
            occ_id = table.occurrence_id
            if occ_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="occurrence_id required for draft roster",
                )
            from app.services.night.draft_roster import (
                roster_ids_to_json,
                validate_draft_roster_user_ids,
            )

            occ = await self._get_occurrence(occ_id)
            series = await self._get_series(occ.series_id)
            min_age = payload.get("min_age", table.min_age)
            max_age = payload.get("max_age", table.max_age)
            validated = await validate_draft_roster_user_ids(
                self.db,
                organization_id=series.organization_id,
                host_user_id=table.created_by_user_id,
                min_age=min_age,
                max_age=max_age,
                user_ids=roster_payload,
            )
            table.draft_roster_user_ids = roster_ids_to_json(validated)
        for key, value in payload.items():
            setattr(table, key, value)
        if "max_players" in payload and payload["max_players"] is not None:
            await self._sync_last_full_at(table.id)
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def cancel_table(
        self, night_table_id: UUID, user: User, now_utc: Optional[datetime] = None
    ) -> NightTable:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        table = await self._get_night_table(night_table_id)
        if table.status not in (
            NightTableStatus.DRAFT.value,
            NightTableStatus.PUBLISHED.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table cannot be cancelled",
            )
        org_id = await self._table_organization_id(table)
        allowed = (
            user.global_role == GlobalRole.SUPER_ADMIN
            or table.created_by_user_id == user.id
        )
        if not allowed and org_id:
            admin_org_ids = await self._admin_organization_ids(user)
            if admin_org_ids is None or org_id in admin_org_ids:
                allowed = True
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot cancel this table",
            )

        old_table_status = table.status
        table.status_before_cancel = table.status
        table.cancel_cause = NightCancelCause.ADMIN.value
        table.status = NightTableStatus.CANCELLED.value
        table.cancelled_at = now_utc
        bookings = await self.db.execute(
            select(NightBooking).where(
                NightBooking.night_table_id == table.id,
                NightBooking.status != NightBookingStatus.CANCELLED.value,
            )
        )
        booking_rows = list(bookings.scalars().all())
        for booking in booking_rows:
            prior = booking.status
            booking.status_before_cancel = booking.status
            booking.cancel_cause = NightCancelCause.ADMIN.value
            booking.status = NightBookingStatus.CANCELLED.value
            await self._audit_booking(
                action="booking.cancelled",
                booking=booking,
                table=table,
                actor_id=user.id,
                cancel_cause=NightCancelCause.ADMIN.value,
                old_status=prior,
                new_status=NightBookingStatus.CANCELLED.value,
            )
        await self._audit_table_status(
            table, old_table_status, table.status, user.id
        )
        from app.services.night_table_image_service import NightTableImageService

        await NightTableImageService(self.db).purge_uploaded_cover(table)
        await self.db.commit()
        for booking in booking_rows:
            self._queue_email("table_cancelled", booking_id=str(booking.id))
        await self.db.refresh(table)
        return table

    async def restore_table(
        self, night_table_id: UUID, user: User
    ) -> NightTable:
        table = await self._get_night_table(night_table_id)
        if table.status != NightTableStatus.CANCELLED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table is not cancelled",
            )
        if (
            table.cancel_cause != NightCancelCause.ADMIN.value
            or not table.status_before_cancel
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table cannot be restored",
            )

        org_id = await self._table_organization_id(table)
        allowed = (
            user.global_role == GlobalRole.SUPER_ADMIN
            or table.created_by_user_id == user.id
        )
        if not allowed and org_id:
            admin_org_ids = await self._admin_organization_ids(user)
            if admin_org_ids is None or org_id in admin_org_ids:
                allowed = True
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot restore this table",
            )

        restore_status = table.status_before_cancel
        if restore_status in (
            NightTableStatus.DRAFT.value,
            NightTableStatus.PUBLISHED.value,
        ):
            if not table.occurrence_id or not table.room_table_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This table cannot be restored to an active status",
                )
            await self._validate_table_location(
                table.occurrence_id,
                table.room_table_id,
                exclude_table_id=table.id,
            )

        old_table_status = table.status
        table.status = restore_status
        table.cancelled_at = None
        table.status_before_cancel = None
        table.cancel_cause = None

        bookings = await self.db.execute(
            select(NightBooking).where(
                NightBooking.night_table_id == table.id,
                NightBooking.cancel_cause == NightCancelCause.ADMIN.value,
            )
        )
        restored_booking_ids: list[str] = []
        for booking in bookings.scalars().all():
            if booking.status_before_cancel:
                booking.status = booking.status_before_cancel
            else:
                booking.status = NightBookingStatus.CANCELLED.value
            booking.status_before_cancel = None
            booking.cancel_cause = None
            if booking.status != NightBookingStatus.CANCELLED.value:
                restored_booking_ids.append(str(booking.id))

        await self._audit_table_status(
            table, old_table_status, table.status, user.id
        )
        await self.db.commit()
        for bid in restored_booking_ids:
            self._queue_email("booking_confirmed", booking_id=bid)
        await self.db.refresh(table)
        return table

    async def _assert_admin_may_manage_table(self, user: User, table: NightTable) -> None:
        if not await is_platform_admin(user, self.db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins can manage tables",
            )
        org_id = await self._table_organization_id(table)
        if org_id:
            admin_org_ids = await self._admin_organization_ids(user)
            if admin_org_ids is not None and org_id not in admin_org_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You cannot manage this table",
                )

    async def _apply_payment_updates(
        self, table: NightTable, data: NightTableCloseRequest
    ) -> list[NightBooking]:
        confirmed = await self.db.execute(
            select(NightBooking).where(
                NightBooking.night_table_id == table.id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
        )
        confirmed_list = list(confirmed.scalars().all())
        payment_map = {
            p.booking_id: (p.paid, p.no_show) for p in data.payments
        }
        for booking in confirmed_list:
            if booking.id not in payment_map:
                continue
            paid, no_show = payment_map[booking.id]
            if paid and no_show:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="paid and no_show cannot both be true",
                )
            booking.paid = paid
            booking.no_show = no_show
        return confirmed_list

    async def _assert_collector_may_manage_table(
        self, user: User, table: NightTable
    ) -> UUID:
        org_id = await self._table_organization_id(table)
        if org_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Night table not found",
            )
        mem_svc = OrganizationMembershipService(self.db)
        await mem_svc.assert_can_collect_payments_for_org(user, org_id)
        return org_id

    async def _record_payment_audit_rows(
        self,
        *,
        table: NightTable,
        confirmed_list: list[NightBooking],
        old_paid: dict[UUID, bool],
        old_no_show: dict[UUID, bool],
        payment_map: dict[UUID, tuple[bool, bool]],
        actor: User,
        organization_id: UUID,
    ) -> None:
        from app.services.audit_service import AuditService

        user_ids = {b.user_id for b in confirmed_list if b.id in payment_map}
        users_by_id: dict[UUID, User] = {}
        if user_ids:
            result = await self.db.execute(
                select(User).where(User.id.in_(user_ids))
            )
            users_by_id = {u.id: u for u in result.scalars().all()}

        audit = AuditService(self.db)
        for booking in confirmed_list:
            if booking.id not in payment_map:
                continue
            new_paid, new_no_show = payment_map[booking.id]
            old_p = old_paid.get(booking.id, False)
            old_n = old_no_show.get(booking.id, False)
            if old_p == new_paid and old_n == new_no_show:
                continue
            user_row = users_by_id.get(booking.user_id)
            player_name = (
                (user_row.full_name or user_row.email) if user_row else "Unknown"
            )
            shared = {
                "player_name": player_name,
                "table_title": table.title,
                "night_table_id": str(table.id),
            }
            action = (
                "booking.no_show"
                if new_no_show and not old_n
                else "PAYMENT"
            )
            await audit.record_org_action(
                actor_id=actor.id,
                organization_id=organization_id,
                action=action,
                entity_type="night_booking",
                entity_id=booking.id,
                old_data={**shared, "paid": old_p, "no_show": old_n},
                new_data={**shared, "paid": new_paid, "no_show": new_no_show},
            )

    async def _commit_payment_updates(
        self, table: NightTable, data: NightTableCloseRequest, actor: User
    ) -> None:
        if table.status == NightTableStatus.CANCELLED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Payments cannot be updated for this table",
            )
        if not await self._table_player_payments_enabled(table):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Player payments are disabled for this series",
            )
        confirmed = await self.db.execute(
            select(NightBooking).where(
                NightBooking.night_table_id == table.id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
        )
        confirmed_list = list(confirmed.scalars().all())
        old_paid = {b.id: b.paid for b in confirmed_list}
        old_no_show = {b.id: b.no_show for b in confirmed_list}
        payment_map = {
            p.booking_id: (p.paid, p.no_show) for p in data.payments
        }
        org_id = await self._table_organization_id(table)

        await self._apply_payment_updates(table, data)
        if org_id:
            await self._record_payment_audit_rows(
                table=table,
                confirmed_list=confirmed_list,
                old_paid=old_paid,
                old_no_show=old_no_show,
                payment_map=payment_map,
                actor=actor,
                organization_id=org_id,
            )
        if table.status in (
            NightTableStatus.PUBLISHED.value,
            NightTableStatus.SESSION_COMPLETED.value,
            NightTableStatus.COMPLETED.value,
        ):
            from app.services.night.session_close_sweep import (
                reconcile_session_close_status,
            )

            now_utc = datetime.now(tz=ZoneInfo("UTC"))
            await reconcile_session_close_status(
                self.db,
                now_utc=now_utc,
                night_table_id=table.id,
                commit=False,
            )
        await self.db.commit()
        await self.db.refresh(table)

    async def update_table_payments(
        self,
        night_table_id: UUID,
        user: User,
        data: NightTableCloseRequest,
    ) -> NightTable:
        table = await self._get_night_table(night_table_id)
        await self._assert_admin_may_manage_table(user, table)
        await self._commit_payment_updates(table, data, user)
        return table

    async def collector_update_table_payments(
        self,
        night_table_id: UUID,
        user: User,
        data: NightTableCloseRequest,
    ) -> NightTable:
        table = await self._get_night_table(night_table_id)
        await self._assert_collector_may_manage_table(user, table)
        await self._commit_payment_updates(table, data, user)
        return table

    async def admin_set_table_status(
        self,
        night_table_id: UUID,
        user: User,
        target_status: str,
    ) -> NightTable:
        table = await self._get_night_table(night_table_id)
        await self._assert_admin_may_manage_table(user, table)
        current = table.status
        target = target_status

        if current == target:
            return table

        allowed: dict[str, set[str]] = {
            NightTableStatus.DRAFT.value: {
                NightTableStatus.PUBLISHED.value,
                NightTableStatus.CANCELLED.value,
            },
            NightTableStatus.PUBLISHED.value: {
                NightTableStatus.SESSION_COMPLETED.value,
                NightTableStatus.COMPLETED.value,
                NightTableStatus.CANCELLED.value,
            },
            NightTableStatus.SESSION_COMPLETED.value: {
                NightTableStatus.COMPLETED.value,
                NightTableStatus.PUBLISHED.value,
            },
            NightTableStatus.COMPLETED.value: {
                NightTableStatus.SESSION_COMPLETED.value,
                NightTableStatus.ARCHIVED.value,
            },
            NightTableStatus.ARCHIVED.value: {
                NightTableStatus.COMPLETED.value,
            },
        }

        if current == NightTableStatus.CANCELLED.value:
            if (
                table.cancel_cause == NightCancelCause.ADMIN.value
                and table.status_before_cancel
                and target == table.status_before_cancel
            ):
                return await self.restore_table(night_table_id, user)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This status change is not allowed",
            )

        if target not in allowed.get(current, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This status change is not allowed",
            )

        if target == NightTableStatus.CANCELLED.value:
            return await self.cancel_table(night_table_id, user)

        if current == NightTableStatus.DRAFT.value and target == NightTableStatus.PUBLISHED.value:
            return await self.publish_table(night_table_id, user, admin_publish=True)

        if target == NightTableStatus.PUBLISHED.value:
            if not table.occurrence_id or not table.room_table_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This table cannot be published",
                )
            await self._validate_table_location(
                table.occurrence_id,
                table.room_table_id,
                exclude_table_id=table.id,
            )

        old_status = current
        table.status = target
        await self._audit_table_status(table, old_status, target, user.id)
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def close_table(
        self,
        night_table_id: UUID,
        user: User,
        data: NightTableCloseRequest,
    ) -> NightTable:
        table = await self._get_night_table(night_table_id)
        await self._assert_admin_may_manage_table(user, table)
        if table.status not in (
            NightTableStatus.PUBLISHED.value,
            NightTableStatus.SESSION_COMPLETED.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table cannot be closed",
            )

        await self._commit_payment_updates(table, data, user)
        await self.db.refresh(table)
        return table

    async def _table_organization_id(self, table: NightTable) -> Optional[UUID]:
        if not table.occurrence_id:
            return None
        occ = await self._get_occurrence(table.occurrence_id)
        return occ.series.organization_id

    async def _table_player_payments_enabled(self, table: NightTable) -> bool:
        if not table.occurrence_id:
            return True
        occ = await self._get_occurrence(table.occurrence_id)
        return bool(occ.series.player_payments_enabled)

    async def _occurrence_for_table(
        self, table: NightTable
    ) -> Optional[NightOccurrence]:
        if not table.occurrence_id:
            return None
        return await self._get_occurrence(table.occurrence_id)

    async def _player_for_booking(self, user_id: UUID) -> User:
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    async def _audit_table_status(
        self,
        table: NightTable,
        old_status: str,
        new_status: str,
        actor_id: Optional[UUID],
    ) -> None:
        from app.services.night.session_audit import record_table_status_audit

        org_id = await self._table_organization_id(table)
        if not org_id:
            return
        occ = await self._occurrence_for_table(table)
        await record_table_status_audit(
            self.db,
            organization_id=org_id,
            table=table,
            occurrence=occ,
            old_status=old_status,
            new_status=new_status,
            actor_id=actor_id,
        )

    async def _audit_booking(
        self,
        *,
        action: str,
        booking: NightBooking,
        table: NightTable,
        actor_id: Optional[UUID],
        cancel_cause: Optional[str] = None,
        old_status: Optional[str] = None,
        new_status: Optional[str] = None,
    ) -> None:
        from app.services.night.session_audit import record_booking_audit

        org_id = await self._table_organization_id(table)
        if not org_id:
            return
        occ = await self._occurrence_for_table(table)
        player = await self._player_for_booking(booking.user_id)
        extra_old: dict = {}
        extra_new: dict = {}
        if cancel_cause:
            extra_new["cancel_cause"] = cancel_cause
        if old_status is not None:
            extra_old["status"] = old_status
        if new_status is not None:
            extra_new["status"] = new_status
        await record_booking_audit(
            self.db,
            organization_id=org_id,
            action=action,
            booking=booking,
            table=table,
            occurrence=occ,
            player=player,
            actor_id=actor_id,
            old_data=extra_old or None,
            new_data=extra_new or None,
        )

    async def venue_path_for_room_table(
        self, room_table_id: Optional[UUID]
    ) -> Optional[str]:
        if room_table_id is None:
            return None
        result = await self.db.execute(
            select(Venue.name, Room.name, RoomTable.label)
            .select_from(RoomTable)
            .join(Room, RoomTable.room_id == Room.id)
            .join(Venue, Room.venue_id == Venue.id)
            .where(RoomTable.id == room_table_id)
        )
        row = result.one_or_none()
        if row is None:
            return None
        venue_name, room_name, label = row
        return f"{venue_name} · {room_name} · {label}"

    async def roster_for_table(
        self, table: NightTable
    ) -> tuple[
        Optional[NightTableParticipantRead],
        list[NightTableParticipantRead],
        list[NightTableParticipantRead],
    ]:
        host_user = await self.db.get(User, table.created_by_user_id)
        host = None
        from app.services.night.participants import participant_from_user

        host = participant_from_user(host_user) if host_user else None
        result = await self.db.execute(
            select(NightBooking, User)
            .join(User, NightBooking.user_id == User.id)
            .where(
                NightBooking.night_table_id == table.id,
                NightBooking.status != NightBookingStatus.CANCELLED.value,
            )
            .order_by(NightBooking.created_at)
        )
        confirmed: list[NightTableParticipantRead] = []
        waitlist: list[NightTableParticipantRead] = []
        for booking, player in result.all():
            participant = participant_from_user(player)
            if booking.status == NightBookingStatus.CONFIRMED.value:
                confirmed.append(participant)
            elif booking.status == NightBookingStatus.WAITING_LIST.value:
                waitlist.append(participant)
        return host, confirmed, waitlist

    async def list_my_bookings(self, user: User) -> list[dict]:
        now_utc = datetime.now(tz=ZoneInfo("UTC"))
        result = await self.db.execute(
            select(
                NightBooking,
                NightTable,
                NightOccurrence,
                Organization,
                NightSeries,
            )
            .join(NightTable, NightBooking.night_table_id == NightTable.id)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .join(Organization, NightSeries.organization_id == Organization.id)
            .where(
                NightBooking.user_id == user.id,
                NightBooking.status != NightBookingStatus.CANCELLED.value,
                NightTable.status != NightTableStatus.CANCELLED.value,
                Organization.archived_at.is_(None),
            )
            .order_by(NightOccurrence.starts_at.desc())
        )
        rows: list[dict] = []
        for booking, table, occ, org, series in result.all():
            rows.append(
                {
                    "id": booking.id,
                    "night_table_id": booking.night_table_id,
                    "status": booking.status,
                    "paid": booking.paid,
                    "player_payments_enabled": bool(series.player_payments_enabled),
                    "table_title": table.title,
                    "occurrence_starts_at": occ.starts_at,
                    "occurrence_ends_at": occ.ends_at,
                    "organization_id": org.id,
                    "organization_name": org.name,
                    "organization_slug": org.slug,
                    "organization_timezone": org.timezone,
                    "is_upcoming": occ.starts_at > now_utc,
                }
            )
        rows.sort(
            key=lambda r: (
                0 if r["is_upcoming"] else 1,
                r["occurrence_starts_at"],
            )
        )
        for row in rows:
            row.pop("is_upcoming", None)
        return rows

    async def get_my_booking(
        self, night_table_id: UUID, user_id: UUID
    ) -> Optional[NightBooking]:
        result = await self.db.execute(
            select(NightBooking).where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.user_id == user_id,
                NightBooking.status != NightBookingStatus.CANCELLED.value,
            )
        )
        return result.scalar_one_or_none()

    async def get_table_detail(
        self,
        night_table_id: UUID,
        viewer: Optional[User] = None,
    ) -> tuple[NightTable, Optional[GameSystem], Optional[NightOccurrence]]:
        await self.release_expired_draft_room_holds()
        table = await self._get_night_table(night_table_id)
        if table.status == NightTableStatus.PUBLISHED.value:
            if table.occurrence_id is None:
                raise HTTPException(status_code=404, detail="Night table not found")
            occ = await self._get_occurrence(table.occurrence_id)
            org_id = occ.series.organization_id
            org_result = await self.db.execute(
                select(Organization).where(Organization.id == org_id)
            )
            org = org_result.scalar_one_or_none()
            if org is None:
                raise HTTPException(status_code=404, detail="Night table not found")
            mem = OrganizationMembershipService(self.db)
            if not await mem.can_view_org_nights(viewer, org):
                raise HTTPException(status_code=404, detail="Night table not found")
        elif viewer is None:
            raise HTTPException(status_code=404, detail="Night table not found")
        elif not (
            (viewer and await is_platform_admin(viewer, self.db))
            or table.created_by_user_id == viewer.id
        ):
            raise HTTPException(status_code=404, detail="Night table not found")
        else:
            occ = (
                await self._get_occurrence(table.occurrence_id)
                if table.occurrence_id
                else None
            )

        system = (
            await self._get_game_system(table.game_system_id)
            if table.game_system_id
            else None
        )
        if table.status == NightTableStatus.PUBLISHED.value and occ is None:
            raise HTTPException(status_code=404, detail="Night table not found")
        return table, system, occ

    async def _venue_organization_id(self, venue_id: UUID) -> UUID:
        result = await self.db.execute(
            select(Venue.organization_id).where(Venue.id == venue_id)
        )
        org_id = result.scalar_one_or_none()
        if org_id is None:
            raise HTTPException(status_code=404, detail="Venue not found")
        return org_id

    async def _room_organization_id(self, room_id: UUID) -> UUID:
        result = await self.db.execute(
            select(Venue.organization_id)
            .join(Room, Room.venue_id == Venue.id)
            .where(Room.id == room_id)
        )
        org_id = result.scalar_one_or_none()
        if org_id is None:
            raise HTTPException(status_code=404, detail="Room not found")
        return org_id

    async def list_tables_for_occurrence(
        self, occurrence_id: UUID
    ) -> list[NightTable]:
        await self.run_archive_sweep()
        result = await self.db.execute(
            select(NightTable).where(
                NightTable.occurrence_id == occurrence_id,
                NightTable.status == NightTableStatus.PUBLISHED.value,
            )
        )
        return list(result.scalars().all())

    async def taken_room_table_ids_for_occurrence(
        self, occurrence_id: UUID, now_utc: Optional[datetime] = None
    ) -> set[UUID]:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        await self.release_expired_draft_room_holds(now_utc)
        result = await self.db.execute(
            select(NightTable.room_table_id).where(
                NightTable.occurrence_id == occurrence_id,
                NightTable.room_table_id.isnot(None),
                or_(
                    NightTable.status == NightTableStatus.PUBLISHED.value,
                    NightTable.status == NightTableStatus.DRAFT.value,
                ),
            )
        )
        return set(result.scalars().all())

    async def list_tables_admin(
        self,
        user: User,
        *,
        search: Optional[str] = None,
        status_filter: Optional[str] = None,
        organization_id: Optional[UUID] = None,
        attention: Optional[
            Literal["unpaid", "started", "cancelled"]
        ] = None,
        skip: int = 0,
        limit: int = 50,
        sort: str = "-starts_at",
    ) -> tuple[list[NightTableAdminRead], int]:
        await self.run_archive_sweep()
        query = (
            select(NightTable, User, Organization, NightOccurrence, GameSystem)
            .join(User, NightTable.created_by_user_id == User.id)
            .outerjoin(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .outerjoin(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .outerjoin(Organization, NightSeries.organization_id == Organization.id)
            .outerjoin(GameSystem, NightTable.game_system_id == GameSystem.id)
            .where(Organization.archived_at.is_(None))
            .order_by(NightOccurrence.starts_at.desc().nullslast(), NightTable.title)
        )

        admin_org_ids = await self._admin_organization_ids(user)
        if admin_org_ids is not None:
            if not admin_org_ids:
                return [], 0
            query = query.where(Organization.id.in_(admin_org_ids))
        elif organization_id is not None:
            query = query.where(Organization.id == organization_id)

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
            now_utc = datetime.now(tz=ZoneInfo("UTC"))
            query = query.where(
                NightTable.status == NightTableStatus.PUBLISHED.value,
                NightOccurrence.starts_at <= now_utc,
            )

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

        rows = (await self.db.execute(query)).all()
        out: list[NightTableAdminRead] = []
        for table, host, org, occ, system in rows:
            if (
                admin_org_ids is not None
                and table.status == NightTableStatus.DRAFT.value
                and (org is None or org.id not in admin_org_ids)
            ):
                continue
            confirmed, _ = await self.booking_counts(table.id)
            paid_count = await self.db.execute(
                select(func.count(NightBooking.id)).where(
                    NightBooking.night_table_id == table.id,
                    NightBooking.status == NightBookingStatus.CONFIRMED.value,
                    NightBooking.paid.is_(True),
                )
            )
            venue_path = await self.venue_path_for_room_table(table.room_table_id)
            host_credits = 0
            if org:
                from app.services.gm_credit_service import GmCreditService

                bal = await GmCreditService(self.db).balance(org.id, host.id)
                host_credits = bal.available
            can_restore = (
                table.status == NightTableStatus.CANCELLED.value
                and table.cancel_cause == NightCancelCause.ADMIN.value
                and bool(table.status_before_cancel)
            )
            out.append(
                NightTableAdminRead(
                    id=table.id,
                    title=table.title,
                    status=table.status,
                    host_user_id=host.id,
                    host_name=host.full_name or host.email,
                    host_store_credits=host_credits,
                    organization_id=org.id if org else None,
                    organization_name=org.name if org else None,
                    occurrence_starts_at=occ.starts_at if occ else None,
                    venue_path=venue_path,
                    game_system_name=system.name if system else None,
                    confirmed_count=confirmed,
                    paid_count=paid_count.scalar() or 0,
                    cancelled_at=table.cancelled_at,
                    can_restore=can_restore,
                )
            )
        if sort == "title":
            out.sort(key=lambda r: r.title.lower())
        elif sort == "-title":
            out.sort(key=lambda r: r.title.lower(), reverse=True)
        elif sort == "starts_at":
            out.sort(key=lambda r: r.occurrence_starts_at or datetime.min.replace(tzinfo=ZoneInfo("UTC")))
        else:
            out.sort(
                key=lambda r: r.occurrence_starts_at or datetime.min.replace(tzinfo=ZoneInfo("UTC")),
                reverse=True,
            )
        total = len(out)
        return out[skip : skip + limit], total

    async def admin_bookings_for_table(
        self, night_table_id: UUID, user: User
    ) -> list[tuple[NightBooking, User]]:
        if not await is_platform_admin(user, self.db):
            raise HTTPException(status_code=403, detail="Admin access required")
        table = await self._get_night_table(night_table_id)
        org_id = await self._table_organization_id(table)
        if org_id:
            admin_org_ids = await self._admin_organization_ids(user)
            if admin_org_ids is not None and org_id not in admin_org_ids:
                raise HTTPException(status_code=403, detail="Forbidden")
        result = await self.db.execute(
            select(NightBooking, User)
            .join(User, NightBooking.user_id == User.id)
            .where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
            .order_by(NightBooking.created_at)
        )
        return list(result.all())

    # ------------------------------------------------------------------ bookings
    async def book_table(self, night_table_id: UUID, user: User) -> NightBooking:
        from app.services.night.draft_roster import assert_user_may_join_sessions

        assert_user_may_join_sessions(user)
        table = await self._get_night_table(night_table_id)
        if table.status != NightTableStatus.PUBLISHED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table is not available for booking",
            )
        if table.occurrence_id is None or table.max_players is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table is not available for booking",
            )
        now_utc = datetime.now(tz=ZoneInfo("UTC"))
        occ = await self._get_occurrence(table.occurrence_id)
        series = await self._get_series(occ.series_id)
        tz_name = await self._get_org_timezone(series.organization_id)
        if occ.starts_at <= now_utc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This night has already started",
            )
        if not self.is_occurrence_player_visible(series, occ, now_utc, tz_name):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This night is outside the booking window",
            )

        from app.services.night.age_policy import assert_user_meets_table_age

        assert_user_meets_table_age(
            user, min_age=table.min_age, max_age=table.max_age
        )

        existing = await self.db.execute(
            select(NightBooking).where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.user_id == user.id,
                NightBooking.status != NightBookingStatus.CANCELLED.value,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You are already registered for this table",
            )

        overlap = await self._player_time_overlap(
            user.id, occ.starts_at, occ.ends_at, exclude_table_id=night_table_id
        )
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You have an overlapping booking",
            )

        confirmed = await self.db.execute(
            select(func.count(NightBooking.id)).where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
        )
        count = confirmed.scalar() or 0
        if count >= table.max_players:
            series = await self._get_series(occ.series_id)
            if not series.waitlist_enabled:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This table is full and waitlist is disabled",
                )
            _, waitlist_count = await self.booking_counts(night_table_id)
            if (
                table.max_waitlist is not None
                and waitlist_count >= table.max_waitlist
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="The waitlist is full",
                )
            booking_status = NightBookingStatus.WAITING_LIST.value
        else:
            booking_status = NightBookingStatus.CONFIRMED.value

        booking = NightBooking(
            night_table_id=night_table_id,
            user_id=user.id,
            status=booking_status,
        )
        self.db.add(booking)
        await self.db.flush()
        if booking_status == NightBookingStatus.CONFIRMED.value:
            await self._sync_last_full_at(night_table_id)
        audit_action = (
            "booking.confirmed"
            if booking_status == NightBookingStatus.CONFIRMED.value
            else "booking.waitlisted"
        )
        await self._audit_booking(
            action=audit_action,
            booking=booking,
            table=table,
            actor_id=user.id,
            new_status=booking_status,
        )
        await self.db.commit()
        await self.db.refresh(booking)
        if booking_status == NightBookingStatus.CONFIRMED.value:
            self._queue_email("booking_confirmed", booking_id=str(booking.id))
        else:
            self._queue_email("booking_waitlisted", booking_id=str(booking.id))
        return booking

    async def cancel_booking(self, booking_id: UUID, user: User) -> NightBooking:
        result = await self.db.execute(
            select(NightBooking).where(NightBooking.id == booking_id)
        )
        booking = result.scalar_one_or_none()
        if not booking:
            raise HTTPException(status_code=404, detail="Booking not found")
        if booking.user_id != user.id:
            raise HTTPException(status_code=403, detail="Not your booking")
        if booking.status == NightBookingStatus.CANCELLED.value:
            return booking

        was_confirmed = booking.status == NightBookingStatus.CONFIRMED.value
        table_id = booking.night_table_id
        old_booking_status = booking.status
        table = await self._get_night_table(table_id)
        booking.status = NightBookingStatus.CANCELLED.value
        await self.db.flush()

        promoted_id: Optional[UUID] = None
        if was_confirmed:
            promoted_id = await self._promote_waitlist(table_id)

        await self._audit_booking(
            action="booking.cancelled",
            booking=booking,
            table=table,
            actor_id=user.id,
            old_status=old_booking_status,
            new_status=NightBookingStatus.CANCELLED.value,
        )

        await self.db.commit()
        await self.db.refresh(booking)
        if was_confirmed:
            self._queue_email("booking_cancelled_gm", booking_id=str(booking.id))
        if promoted_id:
            self._queue_email("booking_promoted", booking_id=str(promoted_id))
            self._queue_email("booking_promoted_gm", booking_id=str(promoted_id))
        return booking

    async def _promote_waitlist(self, night_table_id: UUID) -> Optional[UUID]:
        table = await self._get_night_table(night_table_id)
        if not table.occurrence_id or table.max_players is None:
            return None
        occ = await self._get_occurrence(table.occurrence_id)
        confirmed = await self.db.execute(
            select(func.count(NightBooking.id)).where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
        )
        if (confirmed.scalar() or 0) >= table.max_players:
            return None
        wl = await self.db.execute(
            select(NightBooking)
            .where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.status == NightBookingStatus.WAITING_LIST.value,
            )
            .order_by(NightBooking.created_at.asc())
        )
        for next_booking in wl.scalars().all():
            overlap = await self._player_time_overlap(
                next_booking.user_id,
                occ.starts_at,
                occ.ends_at,
                exclude_table_id=night_table_id,
            )
            if overlap:
                continue
            old_status = next_booking.status
            next_booking.status = NightBookingStatus.CONFIRMED.value
            await self.db.flush()
            await self._sync_last_full_at(night_table_id)
            await self._audit_booking(
                action="booking.promoted",
                booking=next_booking,
                table=table,
                actor_id=None,
                old_status=old_status,
                new_status=NightBookingStatus.CONFIRMED.value,
            )
            return next_booking.id
        return None

    async def _sync_last_full_at(
        self, night_table_id: UUID, now_utc: Optional[datetime] = None
    ) -> None:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        table = await self._get_night_table(night_table_id)
        if table.max_players is None:
            return
        confirmed, _ = await self.booking_counts(night_table_id)
        if confirmed >= table.max_players:
            table.last_full_at = now_utc
            await self.db.flush()

    async def booking_counts(self, night_table_id: UUID) -> tuple[int, int]:
        confirmed = await self.db.execute(
            select(func.count(NightBooking.id)).where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
        )
        waitlist = await self.db.execute(
            select(func.count(NightBooking.id)).where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.status == NightBookingStatus.WAITING_LIST.value,
            )
        )
        return confirmed.scalar() or 0, waitlist.scalar() or 0

    # ------------------------------------------------------------------ helpers
    async def _gm_occurrence_overlap(
        self,
        user_id: UUID,
        start: datetime,
        end: datetime,
        exclude_table_id: Optional[UUID] = None,
    ) -> Optional[NightTable]:
        from app.domain.night.entity import NightTableCoGm
        from app.domain.shared.entity import NightTableCoGmStatus

        window = (
            NightOccurrence.series_id.in_(self._active_series_ids()),
            NightTable.status.in_(NightTableStatus.holds_seat()),
            NightOccurrence.starts_at < end,
            NightOccurrence.ends_at > start,
        )
        q_primary = (
            select(NightTable)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .where(
                NightTable.created_by_user_id == user_id,
                *window,
            )
        )
        q_co = (
            select(NightTable)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .join(
                NightTableCoGm,
                NightTableCoGm.night_table_id == NightTable.id,
            )
            .where(
                NightTableCoGm.user_id == user_id,
                NightTableCoGm.status == NightTableCoGmStatus.ACCEPTED.value,
                *window,
            )
        )
        if exclude_table_id:
            q_primary = q_primary.where(NightTable.id != exclude_table_id)
            q_co = q_co.where(NightTable.id != exclude_table_id)
        primary = await self.db.execute(q_primary.limit(1))
        hit = primary.scalar_one_or_none()
        if hit:
            return hit
        co_hit = await self.db.execute(q_co.limit(1))
        return co_hit.scalar_one_or_none()

    @staticmethod
    def _active_series_ids():
        return (
            select(NightSeries.id)
            .join(Organization, NightSeries.organization_id == Organization.id)
            .where(Organization.archived_at.is_(None))
        )

    async def _player_time_overlap(
        self,
        user_id: UUID,
        start: datetime,
        end: datetime,
        exclude_table_id: Optional[UUID] = None,
    ) -> bool:
        q = (
            select(NightBooking)
            .join(NightTable, NightBooking.night_table_id == NightTable.id)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .where(
                NightBooking.user_id == user_id,
                NightBooking.status.in_(
                    [
                        NightBookingStatus.CONFIRMED.value,
                        NightBookingStatus.WAITING_LIST.value,
                    ]
                ),
                NightOccurrence.series_id.in_(self._active_series_ids()),
                NightOccurrence.starts_at < end,
                NightOccurrence.ends_at > start,
            )
        )
        if exclude_table_id:
            q = q.where(NightBooking.night_table_id != exclude_table_id)
        night_hit = await self.db.execute(q.limit(1))
        return night_hit.scalar_one_or_none() is not None

    async def _get_series(self, series_id: UUID) -> NightSeries:
        result = await self.db.execute(
            select(NightSeries).where(NightSeries.id == series_id)
        )
        series = result.scalar_one_or_none()
        if not series:
            raise HTTPException(status_code=404, detail="Night series not found")
        return series

    async def _get_active_series(self, series_id: UUID) -> NightSeries:
        """Series that has not been deleted (history keeps using `_get_series`)."""
        series = await self._get_series(series_id)
        if series.deleted_at is not None:
            raise HTTPException(status_code=404, detail="Night series not found")
        return series

    async def _get_org_timezone(self, organization_id: UUID) -> str:
        org = await self.db.get(Organization, organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        return org.timezone

    async def _org_timezones(self, organization_ids: set[UUID]) -> dict[UUID, str]:
        if not organization_ids:
            return {}
        result = await self.db.execute(
            select(Organization.id, Organization.timezone).where(
                Organization.id.in_(organization_ids)
            )
        )
        return {row[0]: row[1] for row in result.all()}

    async def series_room_table_ids_payload(
        self, series: NightSeries
    ) -> Optional[list[UUID]]:
        if not series.locations_restricted:
            return None
        from app.services.night.series_locations import list_series_room_table_ids

        return await list_series_room_table_ids(self.db, series.id)

    async def build_series_read(self, series: NightSeries) -> NightSeriesRead:
        room_table_ids = await self.series_room_table_ids_payload(series)
        return NightSeriesRead(
            id=series.id,
            organization_id=series.organization_id,
            name=series.name,
            local_start_time=series.local_start_time,
            local_end_time=series.local_end_time,
            frequency=series.frequency,
            weekday=series.weekday,
            day_of_month=series.day_of_month,
            occurs_on=series.occurs_on,
            starts_on=series.starts_on,
            week_of_month=series.week_of_month,
            waitlist_enabled=series.waitlist_enabled,
            visible_occurrence_count=series.visible_occurrence_count,
            player_payments_enabled=series.player_payments_enabled,
            min_age=series.min_age,
            max_age=series.max_age,
            locations_restricted=series.locations_restricted,
            room_table_ids=room_table_ids,
        )

    async def build_occurrence_read(
        self,
        occ: NightOccurrence,
        *,
        organization_timezone: str,
        bookable: bool = True,
        grants_cache: Optional[dict[UUID, list[UUID]]] = None,
    ) -> NightOccurrenceRead:
        series = occ.series
        if grants_cache is None:
            from app.services.night.series_locations import (
                batch_series_room_table_ids,
            )

            grants_cache = await batch_series_room_table_ids(
                self.db, {series.id}
            )
        from app.services.night.series_locations import allowed_ids_for_series

        return NightOccurrenceRead(
            id=occ.id,
            series_id=occ.series_id,
            organization_id=series.organization_id,
            organization_timezone=organization_timezone,
            starts_at=occ.starts_at,
            ends_at=occ.ends_at,
            status=occ.status,
            bookable=bookable,
            player_visibility=occ.player_visibility,
            series_min_age=series.min_age,
            series_max_age=series.max_age,
            series_room_table_ids=allowed_ids_for_series(series, grants_cache),
        )

    async def _get_occurrence(self, occurrence_id: UUID) -> NightOccurrence:
        """Occurrence for request handling; 404 when its organisation is archived."""
        occ = await self._load_occurrence(occurrence_id)
        if await OrganizationMembershipService(self.db).is_archived(
            occ.series.organization_id
        ):
            raise HTTPException(status_code=404, detail="Night occurrence not found")
        return occ

    async def _load_occurrence(self, occurrence_id: UUID) -> NightOccurrence:
        result = await self.db.execute(
            select(NightOccurrence)
            .options(selectinload(NightOccurrence.series))
            .where(NightOccurrence.id == occurrence_id)
        )
        occ = result.scalar_one_or_none()
        if not occ:
            raise HTTPException(status_code=404, detail="Night occurrence not found")
        return occ

    async def _get_game_system(self, system_id: UUID) -> GameSystem:
        result = await self.db.execute(
            select(GameSystem).where(GameSystem.id == system_id)
        )
        system = result.scalar_one_or_none()
        if not system:
            raise HTTPException(status_code=404, detail="Game system not found")
        return system

    async def _get_night_table(self, table_id: UUID) -> NightTable:
        result = await self.db.execute(
            select(NightTable).where(NightTable.id == table_id)
        )
        table = result.scalar_one_or_none()
        if not table:
            raise HTTPException(status_code=404, detail="Night table not found")
        if table.occurrence_id:
            # Raises for occurrences of archived organisations.
            await self._get_occurrence(table.occurrence_id)
        return table
