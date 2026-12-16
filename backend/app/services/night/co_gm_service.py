"""Co-GM invitations and roster for night tables."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import EmailMessage, get_email_backend
from app.core.i18n import resolve_ui_locale
from app.core.templates import format_datetime, render_night_booking_email
from app.domain.night.entity import (
    NightOccurrence,
    NightSeries,
    NightTable,
    NightTableCoGm,
)
from app.domain.night.schemas import NightTableCoGmInviteRead, NightTableCoGmRead
from app.domain.organization.entity import Organization
from app.domain.shared.entity import GlobalRole, NightTableCoGmStatus, NightTableStatus
from app.domain.user.entity import User
from app.services.night.participants import participant_from_user
from app.services.organization_membership import OrganizationMembershipService


class NightCoGmService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_for_table(
        self, night_table_id: UUID, *, include_pending_for_host: bool
    ) -> tuple[list[NightTableCoGmRead], list[NightTableCoGmRead]]:
        """Return (accepted, pending) co-GMs."""
        result = await self._db.execute(
            select(NightTableCoGm, User)
            .join(User, NightTableCoGm.user_id == User.id)
            .where(NightTableCoGm.night_table_id == night_table_id)
            .order_by(NightTableCoGm.created_at)
        )
        accepted: list[NightTableCoGmRead] = []
        pending: list[NightTableCoGmRead] = []
        for row, user in result.all():
            item = NightTableCoGmRead(
                user_id=row.user_id,
                status=row.status,
                display_name=user.full_name or user.email,
                avatar_url=participant_from_user(user).avatar_url,
            )
            if row.status == NightTableCoGmStatus.ACCEPTED.value:
                accepted.append(item)
            elif (
                row.status == NightTableCoGmStatus.PENDING.value
                and include_pending_for_host
            ):
                pending.append(item)
        return accepted, pending

    async def accepted_user_ids(self, night_table_id: UUID) -> set[UUID]:
        result = await self._db.execute(
            select(NightTableCoGm.user_id).where(
                NightTableCoGm.night_table_id == night_table_id,
                NightTableCoGm.status == NightTableCoGmStatus.ACCEPTED.value,
            )
        )
        return {row[0] for row in result.all()}

    async def is_accepted_co_gm(self, user_id: UUID, night_table_id: UUID) -> bool:
        return user_id in await self.accepted_user_ids(night_table_id)

    async def invite(
        self,
        table: NightTable,
        inviter: User,
        invitee_user_id: UUID,
    ) -> NightTableCoGmInviteRead:
        if table.created_by_user_id != inviter.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the primary GM can invite a co-GM",
            )
        if table.status not in (
            NightTableStatus.DRAFT.value,
            NightTableStatus.PUBLISHED.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table cannot accept co-GM changes",
            )
        if invitee_user_id == table.created_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Primary GM cannot be a co-GM",
            )
        occ = await self._require_occurrence(table)
        series_org = await self._org_for_table(table)
        membership = OrganizationMembershipService(self._db)
        if not await membership.can_host_night_for_org(
            await self._get_user(invitee_user_id), series_org
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitee must be an organisation GM or admin",
            )

        existing = await self._db.execute(
            select(NightTableCoGm).where(
                NightTableCoGm.night_table_id == table.id,
                NightTableCoGm.user_id == invitee_user_id,
            )
        )
        row = existing.scalar_one_or_none()
        if row and row.status == NightTableCoGmStatus.ACCEPTED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already an accepted co-GM",
            )
        if row and row.status == NightTableCoGmStatus.PENDING.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Invitation already pending",
            )
        if row and row.status == NightTableCoGmStatus.DECLINED.value:
            row.status = NightTableCoGmStatus.PENDING.value
            row.invited_by_user_id = inviter.id
        else:
            row = NightTableCoGm(
                night_table_id=table.id,
                user_id=invitee_user_id,
                status=NightTableCoGmStatus.PENDING.value,
                invited_by_user_id=inviter.id,
            )
            self._db.add(row)
        await self._db.flush()
        invitee = await self._get_user(invitee_user_id)
        await self._send_invite_email(table, occ, invitee, inviter)
        return NightTableCoGmInviteRead(
            night_table_id=table.id,
            user_id=invitee_user_id,
            status=row.status,
        )

    async def accept(self, table: NightTable, user: User) -> NightTableCoGmRead:
        row = await self._get_membership_row(table.id, user.id, pending_only=True)
        if table.status == NightTableStatus.CANCELLED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This table is cancelled",
            )
        occ = await self._require_occurrence(table)
        from app.services.night_service import NightService

        svc = NightService(self._db)
        overlap = await svc._gm_occurrence_overlap(
            user.id, occ.starts_at, occ.ends_at, exclude_table_id=table.id
        )
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="gm_schedule_overlap",
            )
        row.status = NightTableCoGmStatus.ACCEPTED.value
        await self._db.flush()
        return NightTableCoGmRead(
            user_id=user.id,
            status=row.status,
            display_name=user.full_name or user.email,
            avatar_url=participant_from_user(user).avatar_url,
        )

    async def decline(self, table: NightTable, user: User) -> None:
        row = await self._get_membership_row(table.id, user.id, pending_only=True)
        row.status = NightTableCoGmStatus.DECLINED.value
        await self._db.flush()

    async def remove(self, table: NightTable, actor: User, target_user_id: UUID) -> None:
        if table.created_by_user_id != actor.id:
            if actor.id != target_user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the primary GM can remove a co-GM",
                )
        if target_user_id == table.created_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the primary GM",
            )
        result = await self._db.execute(
            select(NightTableCoGm).where(
                NightTableCoGm.night_table_id == table.id,
                NightTableCoGm.user_id == target_user_id,
                NightTableCoGm.status.in_(
                    [
                        NightTableCoGmStatus.PENDING.value,
                        NightTableCoGmStatus.ACCEPTED.value,
                    ]
                ),
            )
        )
        row = result.scalar_one_or_none()
        if not row:
            raise HTTPException(status_code=404, detail="Co-GM not found")
        if actor.id == target_user_id and row.status == NightTableCoGmStatus.PENDING.value:
            row.status = NightTableCoGmStatus.DECLINED.value
        else:
            await self._db.delete(row)
        await self._db.flush()

    async def list_pending_invites_for_user(
        self, user_id: UUID
    ) -> list[NightTableCoGmInviteRead]:
        result = await self._db.execute(
            select(NightTableCoGm, NightTable)
            .join(NightTable, NightTableCoGm.night_table_id == NightTable.id)
            .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .join(Organization, NightSeries.organization_id == Organization.id)
            .where(
                NightTableCoGm.user_id == user_id,
                NightTableCoGm.status == NightTableCoGmStatus.PENDING.value,
                Organization.archived_at.is_(None),
            )
        )
        return [
            NightTableCoGmInviteRead(
                night_table_id=table.id,
                user_id=row.user_id,
                status=row.status,
                table_title=table.title,
            )
            for row, table in result.all()
        ]

    async def gm_recipient_ids(self, table: NightTable) -> list[UUID]:
        ids = [table.created_by_user_id]
        ids.extend(await self.accepted_user_ids(table.id))
        return ids

    async def _get_membership_row(
        self, night_table_id: UUID, user_id: UUID, *, pending_only: bool
    ) -> NightTableCoGm:
        q = select(NightTableCoGm).where(
            NightTableCoGm.night_table_id == night_table_id,
            NightTableCoGm.user_id == user_id,
        )
        if pending_only:
            q = q.where(NightTableCoGm.status == NightTableCoGmStatus.PENDING.value)
        result = await self._db.execute(q)
        row = result.scalar_one_or_none()
        if not row:
            raise HTTPException(status_code=404, detail="Co-GM invitation not found")
        return row

    async def _get_user(self, user_id: UUID) -> User:
        user = await self._db.get(User, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    async def _require_occurrence(self, table: NightTable) -> NightOccurrence:
        if not table.occurrence_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Table has no occurrence",
            )
        occ = await self._db.get(NightOccurrence, table.occurrence_id)
        if not occ:
            raise HTTPException(status_code=404, detail="Occurrence not found")
        return occ

    async def _org_for_table(self, table: NightTable) -> UUID:
        occ = await self._require_occurrence(table)
        from app.services.night_service import NightService

        series = await NightService(self._db)._get_series(occ.series_id)
        return series.organization_id

    async def _send_invite_email(
        self,
        table: NightTable,
        occ: NightOccurrence,
        invitee: User,
        inviter: User,
    ) -> None:
        if not invitee.email_notifications:
            return
        from app.services.night_service import NightService

        svc = NightService(self._db)
        series = await svc._get_series(occ.series_id)
        org = await self._db.get(Organization, series.organization_id)
        if not org:
            return
        locale = (invitee.locale or "en").lower()
        if locale.startswith("nl"):
            loc = "nl"
        else:
            loc = "en"
        tz = org.timezone
        date_str, time_str = format_datetime(occ.starts_at, loc, tz)
        ui = resolve_ui_locale(loc)
        base = settings.FRONTEND_URL.rstrip("/")
        action_url = (
            f"{base}/{ui}/nights/tables/{table.id}/edit"
            if org.slug
            else f"{base}/{ui}/nights/tables/{table.id}"
        )
        subject, html = render_night_booking_email(
            "co_gm_invited",
            loc,
            table_title=table.title,
            when_text=f"{date_str} {time_str}",
            where_text=None,
            action_url=action_url,
            user_name=invitee.full_name,
            intro_extra={"inviter_name": inviter.full_name or inviter.email},
        )
        try:
            backend = get_email_backend()
            await backend.send(
                EmailMessage(
                    to_email=invitee.email,
                    to_name=invitee.full_name,
                    subject=subject,
                    body_html=html,
                )
            )
        except Exception:
            pass