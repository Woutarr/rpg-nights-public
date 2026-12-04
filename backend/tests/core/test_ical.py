"""Tests for ICS calendar builder."""
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.ical import booking_event_uid, build_booking_ics


def test_build_booking_ics_publish():
    booking_id = UUID("11111111-2222-3333-4444-555555555555")
    starts = datetime(2026, 6, 15, 18, 0, tzinfo=ZoneInfo("Europe/Amsterdam"))
    ends = datetime(2026, 6, 15, 22, 0, tzinfo=ZoneInfo("Europe/Amsterdam"))
    body = build_booking_ics(
        booking_id=booking_id,
        summary="D&D Night",
        starts_at=starts,
        ends_at=ends,
        location="Café · Main · T1",
        url="https://app.example/en/org/nights/tables/x",
        cancel=False,
    )
    uid = booking_event_uid(booking_id)
    assert f"UID:{uid}" in body
    assert "METHOD:PUBLISH" in body
    assert "DTSTART:" in body
    assert "DTEND:" in body
    assert "SUMMARY:D&D Night" in body


def test_build_booking_ics_cancel_same_uid():
    booking_id = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    starts = datetime(2026, 1, 1, 12, 0, tzinfo=ZoneInfo("UTC"))
    ends = datetime(2026, 1, 1, 14, 0, tzinfo=ZoneInfo("UTC"))
    body = build_booking_ics(
        booking_id=booking_id,
        summary="Cancelled table",
        starts_at=starts,
        ends_at=ends,
        cancel=True,
    )
    assert "METHOD:CANCEL" in body
    assert "STATUS:CANCELLED" in body
    assert f"UID:{booking_event_uid(booking_id)}" in body