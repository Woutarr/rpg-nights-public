"""Static copy for organisation message digests."""
from __future__ import annotations

from app.domain.messaging.enums import MessageType

LANG_SEPARATOR = "\n\n---\n\n"


def open_seat_header(lang: str, table_count: int) -> str:
    if lang == "nl":
        if table_count == 1:
            return "De volgende tafel is vandaag vrijgekomen:"
        return "De volgende tafels zijn vandaag vrijgekomen:"
    if table_count == 1:
        return "The following table opened up today:"
    return "The following tables opened up today:"


def open_seat_overflow(lang: str, count: int, url: str) -> str:
    if lang == "nl":
        if count == 1:
            return f"...en nog 1 tafel: {url}"
        return f"...en nog {count} tafels: {url}"
    if count == 1:
        return f"...and 1 more table: {url}"
    return f"...and {count} more tables: {url}"


def day_before_seats_full(lang: str, total: int) -> str:
    if lang == "nl":
        if total == 1:
            return "Vol (1 speler)"
        return f"Vol ({total} spelers)"
    if total == 1:
        return "Full (1 player)"
    return f"Full ({total} players)"


def _open_seat_table_count(digest) -> int:
    return sum(len(group.tables) for group in digest.venue_groups)


OPEN_SEAT_STRINGS = {
    "en": {
        "seats": "{available}/{total} available",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "seats": "{available}/{total} beschikbaar",
        "test_prefix": "[Test] ",
    },
}

NEW_TABLES_STRINGS = {
    "en": {
        "header": "New sessions since the last update:",
        "date_header": "{date}",
        "seats": "{available}/{total} available",
        "overflow": "...and {count} more: {url}",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "header": "Nieuwe sessies sinds de laatste update:",
        "date_header": "{date}",
        "seats": "{available}/{total} beschikbaar",
        "overflow": "...en nog {count}: {url}",
        "test_prefix": "[Test] ",
    },
}

CANCELLATIONS_STRINGS = {
    "en": {
        "header": "Cancellations:",
        "occurrence": "The night on {date} is cancelled.",
        "table": "Cancelled: {title} ({date})",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "header": "Afmeldingen:",
        "occurrence": "De avond op {date} is geannuleerd.",
        "table": "Geannuleerd: {title} ({date})",
        "test_prefix": "[Test] ",
    },
}

AVAILABLE_SESSIONS_STRINGS = {
    "en": {
        "header": "Available sessions (next 7 days):",
        "date_header": "{date}",
        "seats": "{available}/{total} available",
        "overflow": "...and {count} more: {url}",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "header": "Beschikbare sessies (komende 7 dagen):",
        "date_header": "{date}",
        "seats": "{available}/{total} beschikbaar",
        "overflow": "...en nog {count}: {url}",
        "test_prefix": "[Test] ",
    },
}

DAY_BEFORE_STRINGS = {
    "en": {
        "header": "Tomorrow's lineup ({date}):",
        "seats": "{available}/{total} available",
        "overflow": "...and {count} more: {url}",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "header": "Line-up morgen ({date}):",
        "seats": "{available}/{total} beschikbaar",
        "overflow": "...en nog {count}: {url}",
        "test_prefix": "[Test] ",
    },
}

STRINGS_BY_TYPE = {
    MessageType.OPEN_SEAT_DIGEST: OPEN_SEAT_STRINGS,
    MessageType.NEW_TABLES: NEW_TABLES_STRINGS,
    MessageType.CANCELLATIONS: CANCELLATIONS_STRINGS,
    MessageType.AVAILABLE_SESSIONS: AVAILABLE_SESSIONS_STRINGS,
    MessageType.DAY_BEFORE_REMINDER: DAY_BEFORE_STRINGS,
}

# Backward compatibility for open-seat tests.
DIGEST_STRINGS = OPEN_SEAT_STRINGS