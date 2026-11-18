"""Archive sweep for club night tables (Europe/Amsterdam week boundaries)."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

AMSTERDAM = ZoneInfo("Europe/Amsterdam")


def amsterdam_week_start(now_utc: datetime) -> datetime:
    """Monday 00:00 Europe/Amsterdam for the week containing now_utc."""
    local = now_utc.astimezone(AMSTERDAM)
    monday_date = local.date() - timedelta(days=local.weekday())
    return datetime.combine(monday_date, time.min, tzinfo=AMSTERDAM)


def occurrence_date_amsterdam(starts_at: datetime) -> datetime.date:
    return starts_at.astimezone(AMSTERDAM).date()
