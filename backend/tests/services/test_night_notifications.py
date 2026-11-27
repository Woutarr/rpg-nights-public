"""Tests for club night booking emails."""
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.services.night.notifications import execute_night_email_task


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
async def test_send_email_swallows_backend_errors():
    from app.services.night.notifications import _send_email

    with patch(
        "app.services.night.notifications.get_email_backend",
    ) as mock_backend:
        mock_backend.return_value.send = AsyncMock(side_effect=RuntimeError("smtp down"))
        await _send_email("player@example.com", "Subject", "<p>Hi</p>")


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