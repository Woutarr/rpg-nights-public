"""Per-session discussion threads."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import (
    NightBooking,
    NightOccurrence,
    NightTable,
    SessionDiscussionMute,
    SessionDiscussionPost,
)
from app.domain.night.schemas import (
    SessionDiscussionMuteUpdate,
    SessionDiscussionPostCreate,
    SessionDiscussionPostRead,
    SessionDiscussionRead,
)
from app.domain.shared.entity import (
    GlobalRole,
    NightBookingStatus,
    NightTableStatus,
)
from app.domain.user.entity import User
from app.services.night.co_gm_service import NightCoGmService
from app.services.night.discussion_digest_sweep import mark_discussion_seen
from app.services.night.discussion_email_preferences import discussion_email_muted
from app.services.night.participants import participant_from_user
from app.services.organization_membership import OrganizationMembershipService

READ_ONLY_STATUSES = frozenset(
    {
        NightTableStatus.ARCHIVED.value,
        NightTableStatus.CANCELLED.value,
    }
)


class SessionDiscussionService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_thread(
        self, table: NightTable, viewer: User
    ) -> SessionDiscussionRead:
        can_access = await self._can_read(table, viewer)
        if not can_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot view this discussion",
            )
        posts = await self._load_posts(table.id)
        await mark_discussion_seen(self._db, table.id, viewer.id)
        can_post = await self._can_post(table, viewer)
        muted = await discussion_email_muted(self._db, viewer, table.id)
        return SessionDiscussionRead(
            night_table_id=table.id,
            posts=posts,
            can_post=can_post,
            read_only=table.status in READ_ONLY_STATUSES,
            discussion_email_muted=muted,
            can_access=True,
        )

    async def create_post(
        self, table: NightTable, author: User, data: SessionDiscussionPostCreate
    ) -> SessionDiscussionPostRead:
        if table.status in READ_ONLY_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Discussion is read-only for this session",
            )
        if not await self._can_post(table, author):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot post in this discussion",
            )
        body = data.body.strip()
        if not body:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message cannot be empty",
            )
        now = datetime.now(tz=timezone.utc)
        post = SessionDiscussionPost(
            night_table_id=table.id,
            author_user_id=author.id,
            body=body,
            updated_at=now,
        )
        self._db.add(post)
        await self._db.flush()
        await self._db.refresh(post)
        return await self._post_to_read(post)

    async def set_mute(
        self, table: NightTable, user: User, data: SessionDiscussionMuteUpdate
    ) -> SessionDiscussionRead:
        if not await self._can_read(table, user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot access this discussion",
            )
        result = await self._db.execute(
            select(SessionDiscussionMute).where(
                SessionDiscussionMute.night_table_id == table.id,
                SessionDiscussionMute.user_id == user.id,
            )
        )
        row = result.scalar_one_or_none()
        desired_enabled = not data.muted
        use_default = bool(user.discussion_email_default)
        now = datetime.now(tz=timezone.utc)
        if desired_enabled == use_default:
            if row is not None:
                await self._db.delete(row)
        elif row is None:
            self._db.add(
                SessionDiscussionMute(
                    night_table_id=table.id,
                    user_id=user.id,
                    emails_enabled=desired_enabled,
                    updated_at=now,
                )
            )
        else:
            row.emails_enabled = desired_enabled
            row.updated_at = now
        await self._db.flush()
        return await self.get_thread(table, user)

    async def _load_posts(self, night_table_id: UUID) -> list[SessionDiscussionPostRead]:
        result = await self._db.execute(
            select(SessionDiscussionPost, User)
            .join(User, SessionDiscussionPost.author_user_id == User.id)
            .where(SessionDiscussionPost.night_table_id == night_table_id)
            .order_by(SessionDiscussionPost.created_at.asc())
        )
        out: list[SessionDiscussionPostRead] = []
        for post, user in result.all():
            out.append(await self._post_to_read(post, author=user))
        return out

    async def _post_to_read(
        self, post: SessionDiscussionPost, author: Optional[User] = None
    ) -> SessionDiscussionPostRead:
        if author is None:
            author = await self._db.get(User, post.author_user_id)
        part = participant_from_user(author) if author else None
        return SessionDiscussionPostRead(
            id=post.id,
            night_table_id=post.night_table_id,
            author_user_id=post.author_user_id,
            author_display_name=part.display_name if part else "Unknown",
            author_avatar_url=part.avatar_url if part else None,
            body=post.body,
            created_at=post.created_at,
        )

    async def _can_read(self, table: NightTable, viewer: User) -> bool:
        if viewer.global_role == GlobalRole.SUPER_ADMIN:
            return True
        org_id = await self._organization_id(table)
        if org_id:
            membership = OrganizationMembershipService(self._db)
            if await membership.can_manage_org(viewer, org_id):
                return True
        if await self._is_confirmed_player(table.id, viewer.id):
            return True
        if table.created_by_user_id == viewer.id:
            return True
        co = NightCoGmService(self._db)
        if await co.is_accepted_co_gm(viewer.id, table.id):
            return True
        return False

    async def _can_post(self, table: NightTable, viewer: User) -> bool:
        if table.status in READ_ONLY_STATUSES:
            return False
        if await self._is_confirmed_player(table.id, viewer.id):
            return True
        if table.created_by_user_id == viewer.id:
            return True
        co = NightCoGmService(self._db)
        return await co.is_accepted_co_gm(viewer.id, table.id)

    async def _is_confirmed_player(self, night_table_id: UUID, user_id: UUID) -> bool:
        result = await self._db.execute(
            select(NightBooking.id).where(
                NightBooking.night_table_id == night_table_id,
                NightBooking.user_id == user_id,
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            ).limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def _organization_id(self, table: NightTable) -> Optional[UUID]:
        if not table.occurrence_id:
            return None
        occ = await self._db.get(NightOccurrence, table.occurrence_id)
        if not occ:
            return None
        from app.services.night_service import NightService

        series = await NightService(self._db)._get_series(occ.series_id)
        return series.organization_id