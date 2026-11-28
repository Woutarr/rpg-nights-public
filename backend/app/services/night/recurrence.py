"""Occurrence date generation for night series."""
from calendar import monthrange
from datetime import date, datetime, timedelta, time
from typing import Iterator
from zoneinfo import ZoneInfo

from app.domain.shared.entity import NightSeriesFrequency


def _combine_local(tz: ZoneInfo, day: date, t: time) -> datetime:
    return datetime(day.year, day.month, day.day, t.hour, t.minute, t.second, tzinfo=tz)


def iter_recurrence_dates(
    frequency: str,
    weekday: int | None,
    day_of_month: int | None,
    tz_name: str,
    range_start: date,
    range_end: date,
    occurs_on: date | None = None,
) -> Iterator[date]:
    """Yield local calendar dates matching series recurrence within [range_start, range_end]."""
    if frequency == NightSeriesFrequency.WEEKLY.value:
        if weekday is None:
            raise ValueError("weekday is required for weekly series")
        current = range_start
        while current <= range_end:
            if current.weekday() == weekday:
                yield current
            current += timedelta(days=1)
    elif frequency == NightSeriesFrequency.MONTHLY.value:
        if day_of_month is None:
            raise ValueError("day_of_month is required for monthly series")
        year, month = range_start.year, range_start.month
        end_year, end_month = range_end.year, range_end.month
        while (year, month) <= (end_year, end_month):
            last_day = monthrange(year, month)[1]
            dom = min(day_of_month, last_day)
            candidate = date(year, month, dom)
            if range_start <= candidate <= range_end:
                yield candidate
            if month == 12:
                year += 1
                month = 1
            else:
                month += 1
    elif frequency == NightSeriesFrequency.ONCE.value:
        if occurs_on is None:
            raise ValueError("occurs_on is required for one-off series")
        if range_start <= occurs_on <= range_end:
            yield occurs_on
    else:
        raise ValueError(f"Unknown frequency: {frequency}")


def _monthly_occurrence_date(year: int, month: int, day_of_month: int) -> date:
    last_day = monthrange(year, month)[1]
    return date(year, month, min(day_of_month, last_day))


def current_open_date(
    frequency: str,
    weekday: int | None,
    day_of_month: int | None,
    today: date,
) -> date:
    """The single local date that should be the open night.

    On a recurrence day, that day. Otherwise the next recurrence day.
    One-off series are not handled here.
    """
    if frequency == NightSeriesFrequency.WEEKLY.value:
        if weekday is None:
            raise ValueError("weekday is required for weekly series")
        days_ahead = (weekday - today.weekday()) % 7
        return today + timedelta(days=days_ahead)
    if frequency == NightSeriesFrequency.MONTHLY.value:
        if day_of_month is None:
            raise ValueError("day_of_month is required for monthly series")
        this_month = _monthly_occurrence_date(today.year, today.month, day_of_month)
        if today <= this_month:
            return this_month
        if today.month == 12:
            return _monthly_occurrence_date(today.year + 1, 1, day_of_month)
        return _monthly_occurrence_date(today.year, today.month + 1, day_of_month)
    raise ValueError(f"current_open_date does not apply to frequency {frequency}")


def occurrence_bounds_for_date(
    tz_name: str,
    local_date: date,
    local_start: time,
    local_end: time,
) -> tuple[datetime, datetime]:
    tz = ZoneInfo(tz_name)
    start = _combine_local(tz, local_date, local_start)
    end = _combine_local(tz, local_date, local_end)
    if end <= start:
        end += timedelta(days=1)
    return start.astimezone(ZoneInfo("UTC")), end.astimezone(ZoneInfo("UTC"))
