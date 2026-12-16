"""Recurrence date generation."""
from datetime import date

import pytest

from app.domain.night.entity import NightSeries
from app.domain.shared.entity import NightSeriesFrequency
from app.services.night.recurrence import (
    iter_recurrence_dates_for_series,
    next_open_occurrence_local_dates,
)


def _series(**kwargs) -> NightSeries:
    base = dict(
        name="Test",
        local_start_time=__import__("datetime").time(19, 0),
        local_end_time=__import__("datetime").time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=2,
    )
    base.update(kwargs)
    return NightSeries(organization_id=__import__("uuid").uuid4(), **base)


def test_monthly_day_of_month_clamps_february():
    series = _series(
        frequency=NightSeriesFrequency.MONTHLY.value,
        weekday=None,
        day_of_month=31,
    )
    dates = list(
        iter_recurrence_dates_for_series(series, date(2026, 1, 1), date(2026, 3, 31))
    )
    assert dates == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]


def test_biweekly_anchor_phase():
    series = _series(
        frequency=NightSeriesFrequency.BIWEEKLY.value,
        weekday=2,
        starts_on=date(2026, 1, 5),
    )
    dates = list(
        iter_recurrence_dates_for_series(series, date(2026, 1, 1), date(2026, 2, 1))
    )
    assert dates == [date(2026, 1, 7), date(2026, 1, 21)]


def test_nth_weekday_monthly():
    series = _series(
        frequency=NightSeriesFrequency.MONTHLY.value,
        weekday=2,
        week_of_month=1,
        day_of_month=None,
    )
    dates = list(
        iter_recurrence_dates_for_series(series, date(2026, 1, 1), date(2026, 2, 28))
    )
    assert dates[0] == date(2026, 1, 7)
    assert dates[1] == date(2026, 2, 4)


def test_horizon_returns_n_dates():
    series = _series(frequency=NightSeriesFrequency.WEEKLY.value, weekday=2)
    out = next_open_occurrence_local_dates(series, date(2026, 12, 2), 4)
    assert len(out) == 4
    assert out[0] == date(2026, 12, 2)
    assert (out[1] - out[0]).days == 7

def test_start_date_bounds_weekly_dates():
    series = _series(starts_on=date(2026, 1, 20))
    dates = list(
        iter_recurrence_dates_for_series(series, date(2026, 1, 1), date(2026, 2, 1))
    )
    assert dates == [date(2026, 1, 21), date(2026, 1, 28)]
