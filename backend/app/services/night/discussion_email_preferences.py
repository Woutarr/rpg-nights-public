"""Default and per-table overrides for session discussion digest mail."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import SessionDiscussionMute
from app.domain.user.entity import User


async def discussion_email_override(
    db: AsyncSession, night_table_id: UUID, user_id: UUID
) -> Optional[bool]:
    """Return explicit emails_enabled when set, else None (use user default)."""
    result = await db.execute(
        select(SessionDiscussionMute.emails_enabled).where(
            SessionDiscussionMute.night_table_id == night_table_id,
            SessionDiscussionMute.user_id == user_id,
        )
    )
    row = result.one_or_none()
    if row is None:
        return None
    return bool(row[0])


async def user_wants_discussion_emails(
    db: AsyncSession, user: User, night_table_id: UUID
) -> bool:
    override = await discussion_email_override(db, night_table_id, user.id)
    if override is not None:
        return override
    return bool(user.discussion_email_default)


async def discussion_email_muted(
    db: AsyncSession, user: User, night_table_id: UUID
) -> bool:
    return not await user_wants_discussion_emails(db, user, night_table_id)