"""Unit tests for night recurrence and game-system name normalization."""
from datetime import date, time
from uuid import uuid4

from app.domain.night.entity import NightSeries
from app.domain.shared.entity import NightSeriesFrequency
from app.services.night.game_system_normalize import normalize_game_system_name
from app.services.night.recurrence import (
    iter_recurrence_dates_for_series,
    next_open_occurrence_local_dates,
    occurrence_bounds_for_date,
)


def _series(**kwargs) -> NightSeries:
    base = dict(
        name="Test",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=2,
    )
    base.update(kwargs)
    return NightSeries(organization_id=uuid4(), **base)


def test_normalize_game_system_dedupes_punctuation():
    assert normalize_game_system_name("D&D 5e") == normalize_game_system_name("d and d 5e")


def test_weekly_recurrence():
    series = _series(frequency=NightSeriesFrequency.WEEKLY.value, weekday=2)
    dates = list(
        iter_recurrence_dates_for_series(series, date(2026, 11, 1), date(2026, 11, 30))
    )
    assert all(d.weekday() == 2 for d in dates)
    assert date(2026, 11, 4) in dates


def test_once_recurrence_in_range():
    occurs = date(2026, 12, 15)
    series = _series(
        frequency=NightSeriesFrequency.ONCE.value,
        weekday=None,
        occurs_on=occurs,
    )
    dates = list(
        iter_recurrence_dates_for_series(series, date(2026, 12, 1), date(2026, 12, 31))
    )
    assert dates == [occurs]


def test_once_recurrence_outside_range():
    series = _series(
        frequency=NightSeriesFrequency.ONCE.value,
        weekday=None,
        occurs_on=date(2026, 12, 15),
    )
    dates = list(
        iter_recurrence_dates_for_series(series, date(2026, 12, 1), date(2026, 12, 10))
    )
    assert dates == []


def test_next_open_date_weekly_is_today_on_series_weekday():
    wednesday = date(2026, 11, 4)
    assert wednesday.weekday() == 2
    series = _series(frequency=NightSeriesFrequency.WEEKLY.value, weekday=2)
    assert next_open_occurrence_local_dates(series, wednesday, 1) == [wednesday]


def test_next_open_date_weekly_rolls_to_next_weekday():
    thursday = date(2026, 11, 5)
    series = _series(frequency=NightSeriesFrequency.WEEKLY.value, weekday=2)
    assert next_open_occurrence_local_dates(series, thursday, 1) == [date(2026, 11, 11)]


def test_next_open_date_monthly_before_on_and_after_day():
    series = _series(
        frequency=NightSeriesFrequency.MONTHLY.value,
        weekday=None,
        day_of_month=15,
    )
    assert next_open_occurrence_local_dates(series, date(2026, 1, 10), 1) == [
        date(2026, 1, 15)
    ]
    assert next_open_occurrence_local_dates(series, date(2026, 1, 15), 1) == [
        date(2026, 1, 15)
    ]
    assert next_open_occurrence_local_dates(series, date(2026, 1, 20), 1) == [
        date(2026, 2, 15)
    ]


def test_next_open_date_monthly_clamps_short_month():
    series = _series(
        frequency=NightSeriesFrequency.MONTHLY.value,
        weekday=None,
        day_of_month=31,
    )
    assert next_open_occurrence_local_dates(series, date(2026, 2, 1), 1) == [
        date(2026, 2, 28)
    ]
    assert next_open_occurrence_local_dates(series, date(2026, 2, 28), 1) == [
        date(2026, 2, 28)
    ]
    assert next_open_occurrence_local_dates(series, date(2026, 3, 1), 1) == [
        date(2026, 3, 31)
    ]


def test_occurrence_bounds_dst_amsterdam():
    start, end = occurrence_bounds_for_date(
        "Europe/Amsterdam",
        date(2026, 3, 25),
        time(19, 0),
        time(23, 0),
    )
    assert start.tzinfo is not None
    assert end > start
