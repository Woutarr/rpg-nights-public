"""Transactional emails for club night bookings."""
from __future__ import annotations

import logging
from typing import Any, Optional
from uuid import UUID

from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.email import EmailAttachment, EmailMessage, get_email_backend
from app.core.i18n import resolve_ui_locale
from app.core.ical import build_booking_ics
from app.core.templates import (
    format_datetime,
    night_calendar_attachment_note,
    render_night_booking_email,
)
from app.domain.night.entity import NightBooking, NightOccurrence, NightTable
from app.domain.organization.entity import Organization
from app.domain.user.entity import User

logger = logging.getLogger(__name__)

NIGHT_EMAIL_KINDS = frozenset(
    {
        "booking_confirmed",
        "booking_waitlisted",
        "booking_promoted",
        "booking_promoted_gm",
        "booking_cancelled_gm",
        "table_cancelled",
        "occurrence_cancelled",
        "series_cancelled_gm",
    }
)

PLAYER_SEAT_ICS_KINDS = frozenset(
    {
        "booking_confirmed",
        "booking_promoted",
        "table_cancelled",
        "occurrence_cancelled",
    }
)

ICS_CANCEL_KINDS = frozenset({"table_cancelled", "occurrence_cancelled"})


def _resolve_locale(user: User) -> str:
    loc = (user.locale or "en").lower()
    if loc.startswith("nl"):
        return "nl"
    if loc.startswith("fr"):
        return "fr"
    return "en"


def _user_wants_booking_email(user: User) -> bool:
    return bool(user.email_notifications)


def _table_url(org_slug: Optional[str], table_id: UUID, locale: str) -> str:
    base = settings.FRONTEND_URL.rstrip("/")
    ui_locale = resolve_ui_locale(locale)
    if org_slug:
        return f"{base}/{ui_locale}/{org_slug}/nights/tables/{table_id}"
    return f"{base}/{ui_locale}/nights/tables/{table_id}"


async def _load_booking_context(
    session, booking_id: UUID
) -> Optional[tuple[NightBooking, NightTable, NightOccurrence, Organization, User]]:
    result = await session.execute(
        select(NightBooking)
        .where(NightBooking.id == booking_id)
        .options(selectinload(NightBooking.night_table))
    )
    booking = result.scalar_one_or_none()
    if not booking:
        return None
    table = booking.night_table
    if not table or not table.occurrence_id:
        return None
    occ_result = await session.execute(
        select(NightOccurrence)
        .where(NightOccurrence.id == table.occurrence_id)
        .options(selectinload(NightOccurrence.series))
    )
    occ = occ_result.scalar_one_or_none()
    if not occ or not occ.series:
        return None
    org = await session.get(Organization, occ.series.organization_id)
    player = await session.get(User, booking.user_id)
    if not org or not player:
        return None
    return booking, table, occ, org, player


async def _venue_path(session, room_table_id: Optional[UUID]) -> Optional[str]:
    if not room_table_id:
        return None
    from app.domain.night.entity import Room, RoomTable, Venue

    result = await session.execute(
        select(Venue.name, Room.name, RoomTable.label)
        .select_from(RoomTable)
        .join(Room, RoomTable.room_id == Room.id)
        .join(Venue, Room.venue_id == Venue.id)
        .where(RoomTable.id == room_table_id)
    )
    row = result.one_or_none()
    if not row:
        return None
    venue_name, room_name, label = row
    return f"{venue_name} · {room_name} · {label}"


def _booking_ics_attachment(
    *,
    booking_id: UUID,
    table_title: str,
    occ: NightOccurrence,
    where_text: Optional[str],
    action_url: str,
    cancel: bool,
) -> EmailAttachment:
    ics_body = build_booking_ics(
        booking_id=booking_id,
        summary=table_title,
        starts_at=occ.starts_at,
        ends_at=occ.ends_at,
        location=where_text,
        url=action_url,
        cancel=cancel,
    )
    return EmailAttachment(
        filename="club-night.ics",
        content=ics_body.encode("utf-8"),
        mime_type="text/calendar",
    )


async def _send_email(
    to_address: str,
    subject: str,
    html: str,
    *,
    to_name: Optional[str] = None,
    attachments: Optional[list[EmailAttachment]] = None,
) -> None:
    try:
        backend = get_email_backend()
        await backend.send(
            EmailMessage(
                to_email=to_address,
                to_name=to_name,
                subject=subject,
                body_html=html,
                attachments=attachments or [],
            )
        )
    except Exception:
        logger.exception("Failed to send night booking email to %s", to_address)


async def _send_series_cancelled_gm(session, table_id: UUID) -> None:
    """Tell a table's GMs it was cancelled because its series was deleted."""
    from app.services.night.co_gm_service import NightCoGmService

    table = await session.get(NightTable, table_id)
    if table is None:
        return
    occ = await session.get(
        NightOccurrence,
        table.occurrence_id,
        options=[selectinload(NightOccurrence.series)],
    )
    if occ is None:
        return
    org = await session.get(Organization, occ.series.organization_id)
    if org is None:
        return
    where_text = await _venue_path(session, table.room_table_id)
    for gm_id in await NightCoGmService(session).gm_recipient_ids(table):
        host = await session.get(User, gm_id)
        if not host or not _user_wants_booking_email(host):
            continue
        locale = _resolve_locale(host)
        date_str, time_str = format_datetime(occ.starts_at, locale, org.timezone)
        subject, html = render_night_booking_email(
            "series_cancelled_gm",
            locale,
            table_title=table.title,
            when_text=f"{date_str} {time_str}",
            where_text=where_text,
            action_url=_table_url(org.slug, table.id, locale),
            user_name=host.full_name,
        )
        await _send_email(host.email, subject, html, to_name=host.full_name)


async def execute_night_email_task(kind: str, **payload: Any) -> None:
    if kind not in NIGHT_EMAIL_KINDS:
        logger.warning("Unknown night email kind: %s", kind)
        return

    async with AsyncSessionLocal() as session:
        if kind in (
            "booking_confirmed",
            "booking_waitlisted",
            "booking_promoted",
            "table_cancelled",
        ):
            booking_id = UUID(payload["booking_id"])
            ctx = await _load_booking_context(session, booking_id)
            if not ctx:
                return
            booking, table, occ, org, player = ctx
            if not _user_wants_booking_email(player):
                return
            locale = _resolve_locale(player)
            date_str, time_str = format_datetime(
                occ.starts_at, locale, org.timezone
            )
            when_text = f"{date_str} {time_str}"
            where_text = await _venue_path(session, table.room_table_id)
            template_key = kind if kind != "table_cancelled" else "table_cancelled"
            if kind == "booking_promoted":
                template_key = "booking_promoted"
            action_url = _table_url(org.slug, table.id, locale)
            includes_ics = kind in PLAYER_SEAT_ICS_KINDS
            subject, html = render_night_booking_email(
                template_key,
                locale,
                table_title=table.title,
                when_text=when_text,
                where_text=where_text,
                action_url=action_url,
                user_name=player.full_name,
                calendar_note=(
                    night_calendar_attachment_note(
                        locale, cancel=kind in ICS_CANCEL_KINDS
                    )
                    if includes_ics
                    else None
                ),
            )
            attachments: list[EmailAttachment] = []
            if includes_ics:
                attachments.append(
                    _booking_ics_attachment(
                        booking_id=booking.id,
                        table_title=table.title,
                        occ=occ,
                        where_text=where_text,
                        action_url=action_url,
                        cancel=kind in ICS_CANCEL_KINDS,
                    )
                )
            await _send_email(
                player.email,
                subject,
                html,
                to_name=player.full_name,
                attachments=attachments,
            )
            return

        if kind == "series_cancelled_gm":
            await _send_series_cancelled_gm(session, UUID(payload["table_id"]))
            return

        if kind == "occurrence_cancelled":
            booking_id = UUID(payload["booking_id"])
            ctx = await _load_booking_context(session, booking_id)
            if not ctx:
                return
            booking, table, occ, org, player = ctx
            if not _user_wants_booking_email(player):
                return
            locale = _resolve_locale(player)
            date_str, time_str = format_datetime(
                occ.starts_at, locale, org.timezone
            )
            action_url = _table_url(org.slug, table.id, locale)
            where_text = await _venue_path(session, table.room_table_id)
            subject, html = render_night_booking_email(
                "occurrence_cancelled",
                locale,
                table_title=table.title,
                when_text=f"{date_str} {time_str}",
                where_text=where_text,
                action_url=action_url,
                user_name=player.full_name,
                calendar_note=night_calendar_attachment_note(locale, cancel=True),
            )
            await _send_email(
                player.email,
                subject,
                html,
                to_name=player.full_name,
                attachments=[
                    _booking_ics_attachment(
                        booking_id=booking.id,
                        table_title=table.title,
                        occ=occ,
                        where_text=where_text,
                        action_url=action_url,
                        cancel=True,
                    )
                ],
            )
            return

        if kind in ("booking_promoted_gm", "booking_cancelled_gm"):
            booking_id = UUID(payload["booking_id"])
            ctx = await _load_booking_context(session, booking_id)
            if not ctx:
                return
            _booking, table, occ, org, player = ctx
            from app.services.night.co_gm_service import NightCoGmService

            gm_ids = await NightCoGmService(session).gm_recipient_ids(table)
            template_key = (
                "booking_promoted_gm"
                if kind == "booking_promoted_gm"
                else "booking_cancelled_gm"
            )
            player_name = player.full_name or player.email
            where_text = await _venue_path(session, table.room_table_id)
            for gm_id in gm_ids:
                host = await session.get(User, gm_id)
                if not host or not _user_wants_booking_email(host):
                    continue
                locale = _resolve_locale(host)
                date_str, time_str = format_datetime(
                    occ.starts_at, locale, org.timezone
                )
                subject, html = render_night_booking_email(
                    template_key,
                    locale,
                    table_title=table.title,
                    when_text=f"{date_str} {time_str}",
                    where_text=where_text,
                    action_url=_table_url(org.slug, table.id, locale),
                    user_name=host.full_name,
                    intro_extra={"player_name": player_name},
                )
                await _send_email(
                    host.email, subject, html, to_name=host.full_name
                )
            return


def schedule_night_email_tasks(
    background_tasks: BackgroundTasks, tasks: list[dict[str, Any]]
) -> None:
    for task in tasks:
        kind = task.get("kind")
        payload = {k: v for k, v in task.items() if k != "kind"}
        background_tasks.add_task(execute_night_email_task, kind, **payload)