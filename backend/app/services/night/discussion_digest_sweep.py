"""Hourly digest emails for session discussions (08:00–22:00 org local time)."""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import and_, exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import EmailMessage, get_email_backend
from app.core.i18n import resolve_ui_locale
from app.core.templates import format_datetime, render_night_booking_email
from app.domain.night.entity import (
    DiscussionDigestSweep,
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
    SessionDiscussionCursor,
    SessionDiscussionPost,
)
from app.domain.organization.entity import Organization
from app.domain.shared.entity import NightBookingStatus
from app.domain.user.entity import User
from app.services.night.co_gm_service import NightCoGmService
from app.services.night.discussion_email_preferences import user_wants_discussion_emails

logger = logging.getLogger(__name__)

DISCUSSION_DIGEST_HOUR_START = 8
DISCUSSION_DIGEST_HOUR_END = 22
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _in_digest_window(local_hour: int) -> bool:
    return DISCUSSION_DIGEST_HOUR_START <= local_hour <= DISCUSSION_DIGEST_HOUR_END


def _resolve_email_locale(user: User) -> str:
    loc = (user.locale or "en").lower()
    if loc.startswith("nl"):
        return "nl"
    if loc.startswith("fr"):
        return "fr"
    return "en"


async def discussion_recipient_ids(db: AsyncSession, table: NightTable) -> set[UUID]:
    co = NightCoGmService(db)
    recipient_ids: set[UUID] = set(await co.gm_recipient_ids(table))
    bookings = await db.execute(
        select(NightBooking.user_id).where(
            NightBooking.night_table_id == table.id,
            NightBooking.status == NightBookingStatus.CONFIRMED.value,
        )
    )
    for row in bookings.all():
        recipient_ids.add(row[0])
    return recipient_ids


async def _load_cursor(
    db: AsyncSession, night_table_id: UUID, user_id: UUID
) -> Optional[SessionDiscussionCursor]:
    result = await db.execute(
        select(SessionDiscussionCursor).where(
            SessionDiscussionCursor.night_table_id == night_table_id,
            SessionDiscussionCursor.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def mark_discussion_seen(
    db: AsyncSession,
    night_table_id: UUID,
    user_id: UUID,
    now: datetime | None = None,
) -> None:
    now = now or datetime.now(tz=timezone.utc)
    stmt = (
        insert(SessionDiscussionCursor)
        .values(
            id=uuid4(),
            night_table_id=night_table_id,
            user_id=user_id,
            last_seen_at=now,
            last_notified_at=None,
        )
        .on_conflict_do_update(
            constraint="uq_session_discussion_cursors_table_user",
            set_={"last_seen_at": now},
        )
    )
    await db.execute(stmt)
    await db.flush()


async def _has_unnotified_posts_from_others(
    db: AsyncSession,
    night_table_id: UUID,
    user_id: UUID,
    cursor: Optional[SessionDiscussionCursor],
) -> bool:
    seen = cursor.last_seen_at if cursor else _EPOCH
    notified = cursor.last_notified_at if cursor else None
    # Already emailed and they have not opened the thread since; do not nag again.
    if notified is not None and notified >= seen:
        return False
    stmt = select(
        exists().where(
            and_(
                SessionDiscussionPost.night_table_id == night_table_id,
                SessionDiscussionPost.author_user_id != user_id,
                SessionDiscussionPost.created_at > seen,
            )
        )
    )
    result = await db.execute(stmt)
    return bool(result.scalar())


async def _send_digest_email(
    *,
    recipient: User,
    org: Organization,
    table: NightTable,
    occ: NightOccurrence,
) -> None:
    loc = _resolve_email_locale(recipient)
    date_str, time_str = format_datetime(occ.starts_at, loc, org.timezone)
    ui = resolve_ui_locale(loc)
    base = settings.FRONTEND_URL.rstrip("/")
    if org.slug:
        action_url = f"{base}/{ui}/{org.slug}/nights/tables/{table.id}"
    else:
        action_url = f"{base}/{ui}/nights/tables/{table.id}"
    subject, html = render_night_booking_email(
        "discussion_digest",
        loc,
        table_title=table.title,
        when_text=f"{date_str} {time_str}",
        where_text=None,
        action_url=action_url,
        user_name=recipient.full_name,
    )
    if not settings.EMAIL_ENABLED:
        logger.info(
            "Email disabled, would send discussion digest to %s", recipient.email
        )
        return
    try:
        backend = get_email_backend()
        await backend.send(
            EmailMessage(
                to_email=recipient.email,
                to_name=recipient.full_name,
                subject=subject,
                body_html=html,
            )
        )
    except Exception:
        logger.exception(
            "Failed to send discussion digest email to %s", recipient.email
        )


async def _record_digest_sent(
    db: AsyncSession,
    night_table_id: UUID,
    user_id: UUID,
    notified_at: datetime,
) -> None:
    stmt = (
        insert(SessionDiscussionCursor)
        .values(
            id=uuid4(),
            night_table_id=night_table_id,
            user_id=user_id,
            last_seen_at=_EPOCH,
            last_notified_at=notified_at,
        )
        .on_conflict_do_update(
            constraint="uq_session_discussion_cursors_table_user",
            set_={"last_notified_at": notified_at},
        )
    )
    await db.execute(stmt)
    await db.flush()


async def _tables_with_posts_for_org(
    db: AsyncSession, organization_id: UUID
) -> list[NightTable]:
    result = await db.execute(
        select(NightTable)
        .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
        .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
        .where(
            NightSeries.organization_id == organization_id,
            exists().where(
                SessionDiscussionPost.night_table_id == NightTable.id,
            ),
        )
        .distinct()
    )
    return list(result.scalars().all())


async def _try_claim_sweep_slot(
    db: AsyncSession,
    organization_id: UUID,
    local_date: date,
    local_hour: int,
) -> bool:
    stmt = (
        insert(DiscussionDigestSweep)
        .values(
            organization_id=organization_id,
            local_date=local_date,
            local_hour=local_hour,
        )
        .on_conflict_do_nothing(constraint="uq_discussion_digest_sweeps_org_slot")
    )
    result = await db.execute(stmt)
    return result.rowcount > 0


async def run_discussion_digest_sweeps(
    db: AsyncSession, now_utc: Optional[datetime] = None
) -> int:
    """Send pending discussion digests for orgs in the 08:00–22:00 local window."""
    now_utc = now_utc or datetime.now(tz=timezone.utc)
    orgs = await db.execute(
        select(Organization).where(Organization.archived_at.is_(None))
    )
    sent = 0
    dirty = False
    for org in orgs.scalars().all():
        try:
            tz = ZoneInfo(org.timezone or "Europe/Amsterdam")
        except Exception:
            tz = ZoneInfo("Europe/Amsterdam")
        local = now_utc.astimezone(tz)
        if not _in_digest_window(local.hour):
            continue
        claimed = await _try_claim_sweep_slot(
            db, org.id, local.date(), local.hour
        )
        if not claimed:
            continue
        dirty = True
        tables = await _tables_with_posts_for_org(db, org.id)
        for table in tables:
            if not table.occurrence_id:
                continue
            occ = await db.get(NightOccurrence, table.occurrence_id)
            if not occ:
                continue
            for user_id in await discussion_recipient_ids(db, table):
                user = await db.get(User, user_id)
                if not user:
                    continue
                if not await user_wants_discussion_emails(db, user, table.id):
                    continue
                cursor = await _load_cursor(db, table.id, user_id)
                if not await _has_unnotified_posts_from_others(
                    db, table.id, user_id, cursor
                ):
                    continue
                await _send_digest_email(
                    recipient=user,
                    org=org,
                    table=table,
                    occ=occ,
                )
                await _record_digest_sent(db, table.id, user_id, now_utc)
                sent += 1
    if dirty:
        await db.commit()
    return sent


async def run_discussion_digest_for_org(
    db: AsyncSession,
    organization_id: UUID,
    now_utc: datetime,
    *,
    force: bool = False,
) -> int:
    """Run digest for one org (tests). When force=True, skip hour window and sweep claim."""
    org = await db.get(Organization, organization_id)
    if not org:
        return 0
    try:
        tz = ZoneInfo(org.timezone or "Europe/Amsterdam")
    except Exception:
        tz = ZoneInfo("Europe/Amsterdam")
    local = now_utc.astimezone(tz)
    if not force and not _in_digest_window(local.hour):
        return 0
    if not force:
        claimed = await _try_claim_sweep_slot(
            db, org.id, local.date(), local.hour
        )
        if not claimed:
            return 0
    sent = 0
    tables = await _tables_with_posts_for_org(db, org.id)
    for table in tables:
        if not table.occurrence_id:
            continue
        occ = await db.get(NightOccurrence, table.occurrence_id)
        if not occ:
            continue
        for user_id in await discussion_recipient_ids(db, table):
            user = await db.get(User, user_id)
            if not user:
                continue
            if not await user_wants_discussion_emails(db, user, table.id):
                continue
            cursor = await _load_cursor(db, table.id, user_id)
            if not await _has_unnotified_posts_from_others(
                db, table.id, user_id, cursor
            ):
                continue
            await _send_digest_email(
                recipient=user,
                org=org,
                table=table,
                occ=occ,
            )
            await _record_digest_sent(db, table.id, user_id, now_utc)
            sent += 1
    await db.commit()
    return sent