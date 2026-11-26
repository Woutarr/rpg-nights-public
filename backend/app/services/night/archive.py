"""Archive sweep for club night tables (organisation-local week boundaries)."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


def org_week_start(now_utc: datetime, tz_name: str) -> datetime:
    """Monday 00:00 in the organisation timezone for the week containing now_utc."""
    tz = ZoneInfo(tz_name)
    local = now_utc.astimezone(tz)
    monday_date = local.date() - timedelta(days=local.weekday())
    return datetime.combine(monday_date, time.min, tzinfo=tz)


def occurrence_local_date(starts_at: datetime, tz_name: str) -> datetime.date:
    return starts_at.astimezone(ZoneInfo(tz_name)).date()