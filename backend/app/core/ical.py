"""Minimal iCalendar (ICS) builder for club night bookings."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

BOOKING_ICS_UID_DOMAIN = "structura-ludis"


def booking_event_uid(booking_id: UUID) -> str:
    return f"booking-{booking_id}@{BOOKING_ICS_UID_DOMAIN}"


def _ics_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _ics_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%SZ")


def build_booking_ics(
    *,
    booking_id: UUID,
    summary: str,
    starts_at: datetime,
    ends_at: datetime,
    location: str | None = None,
    url: str | None = None,
    cancel: bool = False,
) -> str:
    """Build a VCALENDAR body for a single booking event."""
    uid = booking_event_uid(booking_id)
    now = _ics_utc(datetime.now(tz=ZoneInfo("UTC")))
    method = "CANCEL" if cancel else "PUBLISH"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Structura Ludis//Club Night//EN",
        f"METHOD:{method}",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{now}",
        f"DTSTART:{_ics_utc(starts_at)}",
        f"DTEND:{_ics_utc(ends_at)}",
        f"SUMMARY:{_ics_escape(summary)}",
    ]
    if location:
        lines.append(f"LOCATION:{_ics_escape(location)}")
    if url:
        lines.append(f"URL:{_ics_escape(url)}")
    if cancel:
        lines.append("STATUS:CANCELLED")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(lines) + "\r\n"