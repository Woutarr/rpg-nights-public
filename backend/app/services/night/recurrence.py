"""Occurrence date generation for night series."""
from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, timedelta, time
from typing import Iterator, TYPE_CHECKING

from zoneinfo import ZoneInfo

from app.domain.shared.entity import NightSeriesFrequency

if TYPE_CHECKING:
    from app.domain.night.entity import NightSeries


def _combine_local(tz: ZoneInfo, day: date, t: time) -> datetime:
    return datetime(day.year, day.month, day.day, t.hour, t.minute, t.second, tzinfo=tz)


def _monthly_occurrence_date(year: int, month: int, day_of_month: int) -> date:
    last_day = monthrange(year, month)[1]
    return date(year, month, min(day_of_month, last_day))


def _nth_weekday_in_month(year: int, month: int, weekday: int, week_of_month: int) -> date:
    """week_of_month: 1-4 for nth occurrence, -1 for last."""
    if week_of_month == -1:
        last_day = monthrange(year, month)[1]
        d = date(year, month, last_day)
        while d.weekday() != weekday:
            d -= timedelta(days=1)
        return d
    first = date(year, month, 1)
    shift = (weekday - first.weekday()) % 7
    candidate = first + timedelta(days=shift + 7 * (week_of_month - 1))
    if candidate.month != month:
        raise ValueError("week_of_month is out of range for this month")
    return candidate


def _monthly_by_nth_weekday(year: int, month: int, weekday: int, week_of_month: int) -> date:
    try:
        return _nth_weekday_in_month(year, month, weekday, week_of_month)
    except ValueError:
        return _nth_weekday_in_month(year, month, weekday, -1)


def _biweekly_dates(
    starts_on: date,
    weekday: int,
    range_start: date,
    range_end: date,
) -> Iterator[date]:
    """Every other week, counted from the first `weekday` on or after `starts_on`."""
    d = starts_on + timedelta(days=(weekday - starts_on.weekday()) % 7)
    if d < range_start:
        delta_days = (range_start - d).days
        steps = (delta_days + 13) // 14
        d = d + timedelta(days=14 * steps)
    while d <= range_end:
        yield d
        d += timedelta(days=14)


def iter_recurrence_dates_for_series(
    series: "NightSeries",
    range_start: date,
    range_end: date,
) -> Iterator[date]:
    """Yield local calendar dates matching series recurrence within [range_start, range_end]."""
    frequency = series.frequency
    if frequency != NightSeriesFrequency.ONCE.value and series.starts_on:
        range_start = max(range_start, series.starts_on)
    if frequency == NightSeriesFrequency.WEEKLY.value:
        if series.weekday is None:
            raise ValueError("weekday is required for weekly series")
        current = range_start
        while current <= range_end:
            if current.weekday() == series.weekday:
                yield current
            current += timedelta(days=1)
    elif frequency == NightSeriesFrequency.BIWEEKLY.value:
        if series.weekday is None or series.starts_on is None:
            raise ValueError("weekday and starts_on are required for biweekly series")
        yield from _biweekly_dates(
            series.starts_on, series.weekday, range_start, range_end
        )
    elif frequency == NightSeriesFrequency.MONTHLY.value:
        if series.week_of_month is not None:
            if series.weekday is None:
                raise ValueError("weekday is required for monthly nth-weekday series")
            year, month = range_start.year, range_start.month
            end_year, end_month = range_end.year, range_end.month
            while (year, month) <= (end_year, end_month):
                candidate = _monthly_by_nth_weekday(
                    year, month, series.weekday, series.week_of_month
                )
                if range_start <= candidate <= range_end:
                    yield candidate
                if month == 12:
                    year += 1
                    month = 1
                else:
                    month += 1
        elif series.day_of_month is not None:
            year, month = range_start.year, range_start.month
            end_year, end_month = range_end.year, range_end.month
            while (year, month) <= (end_year, end_month):
                candidate = _monthly_occurrence_date(year, month, series.day_of_month)
                if range_start <= candidate <= range_end:
                    yield candidate
                if month == 12:
                    year += 1
                    month = 1
                else:
                    month += 1
        else:
            raise ValueError("day_of_month or week_of_month is required for monthly series")
    elif frequency == NightSeriesFrequency.ONCE.value:
        if series.occurs_on is None:
            raise ValueError("occurs_on is required for one-off series")
        if range_start <= series.occurs_on <= range_end:
            yield series.occurs_on
    else:
        raise ValueError(f"Unknown frequency: {frequency}")


def next_open_occurrence_local_dates(
    series: "NightSeries",
    today: date,
    count: int,
    now_local: datetime | None = None,
) -> list[date]:
    """Next `count` recurrence local dates that have not started yet (by calendar day).

    For same-day nights that already started, that date is skipped.
    """
    if count < 1:
        return []
    if series.frequency == NightSeriesFrequency.ONCE.value:
        if series.occurs_on is None:
            return []
        if series.occurs_on < today:
            return []
        if series.occurs_on == today and now_local is not None:
            return [series.occurs_on] if count >= 1 else []
        return [series.occurs_on][:count]

    horizon_end = max(today, series.starts_on or today) + timedelta(days=366 * 3)
    candidates = list(
        iter_recurrence_dates_for_series(series, today, horizon_end)
    )
    if now_local is not None:
        filtered: list[date] = []
        for d in candidates:
            if d < today:
                continue
            if d == today and now_local.time() >= series.local_start_time:
                continue
            filtered.append(d)
        candidates = filtered
    return candidates[:count]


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