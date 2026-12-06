"""GDPR: export, preferences, deletion and anonymisation."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import AuditLog
from app.domain.night.entity import NightBooking, NightTable
from app.domain.user.entity import User
DELETION_GRACE_DAYS = 7


async def build_user_data_export(db: AsyncSession, user: User) -> dict[str, Any]:
    bookings = await db.execute(
        select(NightBooking).where(NightBooking.user_id == user.id)
    )
    hosted = await db.execute(
        select(NightTable).where(NightTable.created_by_user_id == user.id)
    )
    return {
        "schema_version": "1.0",
        "exported_at": datetime.now(tz=ZoneInfo("UTC")).isoformat(),
        "user": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "locale": user.locale,
            "birth_date": user.birth_date.isoformat() if user.birth_date else None,
            "privacy_accepted_at": (
                user.privacy_accepted_at.isoformat()
                if user.privacy_accepted_at
                else None
            ),
            "email_notifications": user.email_notifications,
            "discussion_email_default": user.discussion_email_default,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        "bookings": [
            {
                "id": str(b.id),
                "night_table_id": str(b.night_table_id),
                "status": b.status,
                "paid": b.paid,
                "no_show": b.no_show,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in bookings.scalars().all()
        ],
        "hosted_tables": [
            {
                "id": str(t.id),
                "title": t.title,
                "status": t.status,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in hosted.scalars().all()
        ],
    }


async def record_audit(
    db: AsyncSession,
    user_id: uuid.UUID,
    action: str,
    changes: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            entity_type="user",
            entity_id=user_id,
            action=action,
            user_id=user_id,
            new_data=changes or {},
        )
    )


async def request_account_deletion(db: AsyncSession, user: User) -> User:
    now = datetime.now(tz=ZoneInfo("UTC"))
    user.deletion_requested_at = now
    user.is_active = False
    await record_audit(
        db,
        user.id,
        "gdpr.deletion_requested",
        {"deletion_requested_at": now.isoformat()},
    )
    await db.flush()
    return user


async def process_due_account_deletions(db: AsyncSession) -> int:
    cutoff = datetime.now(tz=ZoneInfo("UTC")) - timedelta(days=DELETION_GRACE_DAYS)
    result = await db.execute(
        select(User).where(
            User.deletion_requested_at.is_not(None),
            User.deletion_requested_at <= cutoff,
        )
    )
    count = 0
    for user in result.scalars().all():
        await _anonymize_user(db, user)
        count += 1
    if count:
        await db.commit()
    return count


async def _anonymize_user(db: AsyncSession, user: User) -> None:
    anon_email = f"deleted-{user.id}@anonymous.local"
    user.email = anon_email
    user.full_name = "Deleted user"
    user.hashed_password = "!"
    user.is_active = False
    user.email_verified = False
    user.birth_date = None
    user.pending_email = None
    user.deletion_requested_at = None
    await record_audit(db, user.id, "gdpr.account_anonymized", {})