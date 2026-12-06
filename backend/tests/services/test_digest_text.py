"""Unit tests for digest copy helpers."""
from app.services.messaging.digest_text import (
    day_before_seats_full,
    open_seat_header,
    open_seat_overflow,
)


def test_open_seat_header_singular_and_plural_en():
    assert open_seat_header("en", 1) == "The following table opened up today:"
    assert open_seat_header("en", 2) == "The following tables opened up today:"


def test_open_seat_header_singular_and_plural_nl():
    assert open_seat_header("nl", 1) == "De volgende tafel is vandaag vrijgekomen:"
    assert open_seat_header("nl", 2) == "De volgende tafels zijn vandaag vrijgekomen:"


def test_open_seat_overflow_singular_and_plural():
    url = "https://example.com/nights"
    assert open_seat_overflow("en", 1, url) == f"...and 1 more table: {url}"
    assert open_seat_overflow("en", 3, url) == f"...and 3 more tables: {url}"
    assert open_seat_overflow("nl", 1, url) == f"...en nog 1 tafel: {url}"
    assert open_seat_overflow("nl", 3, url) == f"...en nog 3 tafels: {url}"


def test_day_before_seats_full_singular_and_plural():
    assert day_before_seats_full("en", 1) == "Full (1 player)"
    assert day_before_seats_full("en", 6) == "Full (6 players)"
    assert day_before_seats_full("nl", 1) == "Vol (1 speler)"
    assert day_before_seats_full("nl", 6) == "Vol (6 spelers)"