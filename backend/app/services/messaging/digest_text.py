"""Static copy for organisation message digests."""
from __future__ import annotations

from app.domain.messaging.enums import MessageType

LANG_SEPARATOR = "\n\n---\n\n"

OPEN_SEAT_STRINGS = {
    "en": {
        "header": "The following table(s) opened up today:",
        "seats": "{available}/{total} available",
        "overflow": "...and {count} more tables: {url}",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "header": "De volgende tafel(s) zijn vandaag vrijgekomen:",
        "seats": "{available}/{total} beschikbaar",
        "overflow": "...en nog {count} tafels: {url}",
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
        "seats_full": "Full ({total} players)",
        "overflow": "...and {count} more: {url}",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "header": "Line-up morgen ({date}):",
        "seats": "{available}/{total} beschikbaar",
        "seats_full": "Vol ({total} spelers)",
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