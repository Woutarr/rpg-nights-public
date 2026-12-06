"""Tests for club night booking emails."""
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.core.ical import booking_event_uid
from app.services.night.notifications import (
    _user_wants_booking_email,
    execute_night_email_task,
)


@pytest.mark.asyncio
async def test_execute_night_email_task_unknown_kind_does_not_raise():
    await execute_night_email_task("unknown_kind", booking_id=str(uuid4()))


@pytest.mark.asyncio
async def test_booking_confirmed_send_failure_does_not_raise():
    with patch(
        "app.services.night.notifications._load_booking_context",
        new_callable=AsyncMock,
        return_value=None,
    ):
        await execute_night_email_task("booking_confirmed", booking_id=str(uuid4()))


@pytest.mark.asyncio
async def test_booking_confirmed_skipped_when_email_notifications_off():
    booking_id = uuid4()
    player = MagicMock()
    player.email = "player@example.com"
    player.full_name = "Player"
    player.locale = "en"
    player.email_notifications = False

    table = MagicMock()
    table.id = uuid4()
    table.title = "Table"
    table.occurrence_id = uuid4()
    table.room_table_id = None
    table.created_by_user_id = uuid4()

    occ = MagicMock()
    occ.starts_at = datetime(2026, 1, 1, 20, 0, tzinfo=ZoneInfo("UTC"))
    occ.ends_at = datetime(2026, 1, 1, 23, 0, tzinfo=ZoneInfo("UTC"))
    occ.series = MagicMock()

    org = MagicMock()
    org.slug = "org"
    org.timezone = "UTC"

    booking = MagicMock()
    booking.id = booking_id
    booking.user_id = uuid4()

    with patch(
        "app.services.night.notifications._load_booking_context",
        new_callable=AsyncMock,
        return_value=(booking, table, occ, org, player),
    ), patch(
        "app.services.night.notifications._send_email",
        new_callable=AsyncMock,
    ) as send_mock:
        await execute_night_email_task(
            "booking_confirmed", booking_id=str(booking_id)
        )
    send_mock.assert_not_called()


@pytest.mark.asyncio
async def test_booking_confirmed_includes_ics_attachment():
    booking_id = uuid4()
    player = MagicMock()
    player.email = "player@example.com"
    player.full_name = "Player"
    player.locale = "en"
    player.email_notifications = True

    table = MagicMock()
    table.id = uuid4()
    table.title = "Fate"
    table.occurrence_id = uuid4()
    table.room_table_id = None
    table.created_by_user_id = uuid4()

    occ = MagicMock()
    occ.starts_at = datetime(2026, 3, 1, 19, 0, tzinfo=ZoneInfo("UTC"))
    occ.ends_at = datetime(2026, 3, 1, 22, 0, tzinfo=ZoneInfo("UTC"))
    occ.series = MagicMock()

    org = MagicMock()
    org.slug = "leiden"
    org.timezone = "UTC"

    booking = MagicMock()
    booking.id = booking_id
    booking.user_id = uuid4()

    with patch(
        "app.services.night.notifications._load_booking_context",
        new_callable=AsyncMock,
        return_value=(booking, table, occ, org, player),
    ), patch(
        "app.services.night.notifications._venue_path",
        new_callable=AsyncMock,
        return_value="Venue · Room · T1",
    ), patch(
        "app.services.night.notifications._send_email",
        new_callable=AsyncMock,
    ) as send_mock:
        await execute_night_email_task(
            "booking_confirmed", booking_id=str(booking_id)
        )

    send_mock.assert_called_once()
    html = send_mock.call_args.args[2]
    assert "club-night.ics" in html
    assert "View table" in html
    assert "color: #ffffff" in html
    attachments = send_mock.call_args.kwargs["attachments"]
    assert len(attachments) == 1
    assert attachments[0].filename == "club-night.ics"
    ics = attachments[0].content.decode("utf-8")
    assert booking_event_uid(booking_id) in ics
    assert "METHOD:PUBLISH" in ics


@pytest.mark.asyncio
async def test_waitlisted_sends_without_ics():
    booking_id = uuid4()
    player = MagicMock()
    player.email = "player@example.com"
    player.full_name = "Player"
    player.locale = "en"
    player.email_notifications = True

    table = MagicMock()
    table.id = uuid4()
    table.title = "Full"
    table.occurrence_id = uuid4()
    table.room_table_id = None

    occ = MagicMock()
    occ.starts_at = datetime(2026, 3, 1, 19, 0, tzinfo=ZoneInfo("UTC"))
    occ.ends_at = datetime(2026, 3, 1, 22, 0, tzinfo=ZoneInfo("UTC"))
    occ.series = MagicMock()

    org = MagicMock()
    org.slug = "leiden"
    org.timezone = "UTC"

    booking = MagicMock()
    booking.id = booking_id

    with patch(
        "app.services.night.notifications._load_booking_context",
        new_callable=AsyncMock,
        return_value=(booking, table, occ, org, player),
    ), patch(
        "app.services.night.notifications._venue_path",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.night.notifications._send_email",
        new_callable=AsyncMock,
    ) as send_mock:
        await execute_night_email_task(
            "booking_waitlisted", booking_id=str(booking_id)
        )

    attachments = send_mock.call_args.kwargs["attachments"]
    assert attachments == []


@pytest.mark.asyncio
async def test_send_email_swallows_backend_errors():
    from app.services.night.notifications import _send_email

    with patch(
        "app.services.night.notifications.get_email_backend",
    ) as mock_backend:
        mock_backend.return_value.send = AsyncMock(side_effect=RuntimeError("smtp down"))
        await _send_email("player@example.com", "Subject", "<p>Hi</p>")


def test_user_wants_booking_email():
    opted_in = MagicMock(email_notifications=True)
    opted_out = MagicMock(email_notifications=False)
    assert _user_wants_booking_email(opted_in) is True
    assert _user_wants_booking_email(opted_out) is False


def test_render_night_booking_nl_locale():
    from app.core.templates import render_night_booking_email

    subject, html = render_night_booking_email(
        "booking_confirmed",
        "nl",
        table_title="D&D",
        when_text="1 jan 2026 20:00",
        where_text="Café · Main · T1",
        action_url="http://localhost:3000/nl/org/nights/tables/x",
        user_name="Jan",
    )
    assert "bevestigd" in subject.lower() or "Bevestigd" in subject
    assert "D&amp;D" in html
    assert "Jan" in html


def test_render_night_booking_button_visible_in_gmail_friendly_html():
    from app.core.templates import render_night_booking_email

    _, html = render_night_booking_email(
        "booking_confirmed",
        "en",
        table_title="Test Table",
        when_text="Jan 1, 2026 8:00 PM",
        action_url="http://localhost:3000/en/org/nights/tables/x",
    )
    assert "View table" in html
    assert "color: #ffffff" in html


def test_render_night_booking_calendar_note_add_and_cancel():
    from app.core.templates import (
        night_calendar_attachment_note,
        render_night_booking_email,
    )

    _, add_html = render_night_booking_email(
        "booking_confirmed",
        "en",
        table_title="Table",
        calendar_note=night_calendar_attachment_note("en", cancel=False),
    )
    assert "club-night.ics" in add_html
    assert "add this session" in add_html.lower()

    _, cancel_html = render_night_booking_email(
        "table_cancelled",
        "en",
        table_title="Table",
        calendar_note=night_calendar_attachment_note("en", cancel=True),
    )
    assert "remove this session" in cancel_html.lower()


def test_render_night_booking_waitlist_omits_calendar_note():
    from app.core.templates import render_night_booking_email

    _, html = render_night_booking_email(
        "booking_waitlisted",
        "en",
        table_title="Full",
    )
    assert "club-night.ics" not in html