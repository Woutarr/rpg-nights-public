"""Unit tests for draft room-table hold deadlines."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.services.night.draft_seat_hold import (
    DRAFT_HOLD,
    DRAFT_HOLD_NEAR,
    draft_hold_active,
    draft_hold_deadline,
)

UTC = ZoneInfo("UTC")


def test_far_occurrence_uses_two_day_hold():
    reserved_at = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    occ_start = reserved_at + timedelta(days=7)
    now = reserved_at + timedelta(hours=1)
    assert draft_hold_deadline(occ_start, reserved_at, now) == reserved_at + DRAFT_HOLD
    assert draft_hold_active(occ_start, reserved_at, now)


def test_far_occurrence_expires_after_two_days():
    reserved_at = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    occ_start = reserved_at + timedelta(days=7)
    now = reserved_at + DRAFT_HOLD + timedelta(seconds=1)
    assert not draft_hold_active(occ_start, reserved_at, now)


def test_near_occurrence_uses_two_hour_hold():
    reserved_at = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    occ_start = reserved_at + timedelta(hours=30)
    now = reserved_at + timedelta(minutes=30)
    assert draft_hold_deadline(occ_start, reserved_at, now) == reserved_at + DRAFT_HOLD_NEAR
    assert draft_hold_active(occ_start, reserved_at, now)


def test_entering_near_window_shortens_existing_hold():
    reserved_at = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    occ_start = reserved_at + timedelta(days=5)
    while_occ_far = reserved_at + timedelta(days=1)
    assert occ_start - while_occ_far > timedelta(days=2)
    assert draft_hold_active(occ_start, reserved_at, while_occ_far)

    now_inside_window = occ_start - timedelta(days=1)
    assert not draft_hold_active(occ_start, reserved_at, now_inside_window)
