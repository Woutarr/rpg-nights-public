"""Time-limited draft holds on physical room tables (UTC)."""
from __future__ import annotations

from datetime import datetime, timedelta

DRAFT_HOLD = timedelta(days=2)
DRAFT_HOLD_NEAR = timedelta(hours=2)
NEAR_START = timedelta(days=2)


def draft_hold_deadline(
    occ_starts_at: datetime, reserved_at: datetime, now: datetime
) -> datetime:
    """Instant after which the draft no longer holds the room table (exclusive)."""
    if occ_starts_at - now <= NEAR_START:
        return reserved_at + DRAFT_HOLD_NEAR
    return reserved_at + DRAFT_HOLD


def draft_hold_active(
    occ_starts_at: datetime, reserved_at: datetime, now: datetime
) -> bool:
    return now < draft_hold_deadline(occ_starts_at, reserved_at, now)
