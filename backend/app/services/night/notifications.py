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
from app.core.email import EmailMessage, get_email_backend
from app.core.i18n import resolve_ui_locale
from app.core.templates import format_datetime, render_night_booking_email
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
    }
)


def _resolve_locale(user: User) -> str:
    loc = (user.locale or "en").lower()
    if loc.startswith("nl"):
        return "nl"
    if loc.startswith("fr"):
        return "fr"
    return "en"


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


async def _send_email(to_address: str, subject: str, html: str) -> None:
    try:
        backend = get_email_backend()
        await backend.send(
            EmailMessage(
                to=to_address,
                subject=subject,
                html_body=html,
            )
        )
    except Exception:
        logger.exception("Failed to send night booking email to %s", to_address)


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
            _booking, table, occ, org, player = ctx
            locale = _resolve_locale(player)
            date_str, time_str = format_datetime(
                occ.starts_at, locale, org.timezone
            )
            when_text = f"{date_str} {time_str}"
            where_text = await _venue_path(session, table.room_table_id)
            template_key = kind if kind != "table_cancelled" else "table_cancelled"
            if kind == "booking_promoted":
                template_key = "booking_promoted"
            subject, html = render_night_booking_email(
                template_key,
                locale,
                table_title=table.title,
                when_text=when_text,
                where_text=where_text,
                action_url=_table_url(org.slug, table.id, locale),
                user_name=player.full_name,
            )
            await _send_email(player.email, subject, html)
            return

        if kind == "booking_promoted_gm":
            booking_id = UUID(payload["booking_id"])
            ctx = await _load_booking_context(session, booking_id)
            if not ctx:
                return
            _booking, table, occ, org, player = ctx
            host = await session.get(User, table.created_by_user_id)
            if not host:
                return
            locale = _resolve_locale(host)
            date_str, time_str = format_datetime(
                occ.starts_at, locale, org.timezone
            )
            player_name = player.full_name or player.email
            subject, html = render_night_booking_email(
                "booking_promoted_gm",
                locale,
                table_title=table.title,
                when_text=f"{date_str} {time_str}",
                where_text=await _venue_path(session, table.room_table_id),
                action_url=_table_url(org.slug, table.id, locale),
                user_name=host.full_name,
                intro_extra={"player_name": player_name},
            )
            await _send_email(host.email, subject, html)
            return

        if kind == "booking_cancelled_gm":
            booking_id = UUID(payload["booking_id"])
            ctx = await _load_booking_context(session, booking_id)
            if not ctx:
                return
            _booking, table, occ, org, player = ctx
            host = await session.get(User, table.created_by_user_id)
            if not host:
                return
            locale = _resolve_locale(host)
            date_str, time_str = format_datetime(
                occ.starts_at, locale, org.timezone
            )
            player_name = player.full_name or player.email
            subject, html = render_night_booking_email(
                "booking_cancelled_gm",
                locale,
                table_title=table.title,
                when_text=f"{date_str} {time_str}",
                where_text=await _venue_path(session, table.room_table_id),
                action_url=_table_url(org.slug, table.id, locale),
                user_name=host.full_name,
                intro_extra={"player_name": player_name},
            )
            await _send_email(host.email, subject, html)
            return

        if kind == "occurrence_cancelled":
            booking_id = UUID(payload["booking_id"])
            ctx = await _load_booking_context(session, booking_id)
            if not ctx:
                return
            _booking, table, occ, org, player = ctx
            locale = _resolve_locale(player)
            date_str, time_str = format_datetime(
                occ.starts_at, locale, org.timezone
            )
            subject, html = render_night_booking_email(
                "occurrence_cancelled",
                locale,
                table_title=table.title,
                when_text=f"{date_str} {time_str}",
                where_text=await _venue_path(session, table.room_table_id),
                action_url=_table_url(org.slug, table.id, locale),
                user_name=player.full_name,
            )
            await _send_email(player.email, subject, html)


def schedule_night_email_tasks(
    background_tasks: BackgroundTasks, tasks: list[dict[str, Any]]
) -> None:
    for task in tasks:
        kind = task.get("kind")
        payload = {k: v for k, v in task.items() if k != "kind"}
        background_tasks.add_task(execute_night_email_task, kind, **payload)