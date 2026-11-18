"""Unit tests for night recurrence and normalization."""
from datetime import date, time

import pytest

from app.services.night.game_system_normalize import normalize_game_system_name
from app.services.night.recurrence import (
    iter_recurrence_dates,
    occurrence_bounds_for_date,
)
from app.domain.shared.entity import NightSeriesFrequency


def test_normalize_game_system_dedupes_punctuation():
    assert normalize_game_system_name("D&D 5e") == normalize_game_system_name("d and d 5e")


def test_weekly_recurrence():
    dates = list(
        iter_recurrence_dates(
            NightSeriesFrequency.WEEKLY.value,
            2,
            None,
            "Europe/Amsterdam",
            date(2026, 11, 1),
            date(2026, 11, 30),
        )
    )
    assert all(d.weekday() == 2 for d in dates)
    assert date(2026, 11, 4) in dates


def test_once_recurrence_in_range():
    occurs = date(2026, 12, 15)
    dates = list(
        iter_recurrence_dates(
            NightSeriesFrequency.ONCE.value,
            None,
            None,
            "Europe/Amsterdam",
            date(2026, 12, 1),
            date(2026, 12, 31),
            occurs_on=occurs,
        )
    )
    assert dates == [occurs]


def test_once_recurrence_outside_range():
    dates = list(
        iter_recurrence_dates(
            NightSeriesFrequency.ONCE.value,
            None,
            None,
            "Europe/Amsterdam",
            date(2026, 12, 1),
            date(2026, 12, 10),
            occurs_on=date(2026, 12, 15),
        )
    )
    assert dates == []


def test_monthly_day_clamps_february():
    dates = list(
        iter_recurrence_dates(
            NightSeriesFrequency.MONTHLY.value,
            None,
            31,
            "Europe/Amsterdam",
            date(2026, 1, 1),
            date(2026, 3, 31),
        )
    )
    assert date(2026, 1, 31) in dates
    assert date(2026, 2, 28) in dates
    assert date(2026, 3, 31) in dates


def test_occurrence_bounds_dst_amsterdam():
    start, end = occurrence_bounds_for_date(
        "Europe/Amsterdam",
        date(2026, 3, 25),
        time(19, 0),
        time(23, 0),
    )
    assert start.tzinfo is not None
    assert end > start
