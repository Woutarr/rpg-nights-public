"""Static copy for open-seat digests."""
from __future__ import annotations

DIGEST_STRINGS = {
    "en": {
        "header": "The following table(s) opened up today:",
        "seats": "{available}/{total} available",
        "venue": "{name}",
        "overflow": "...and {count} more tables: {url}",
        "test_prefix": "[Test] ",
    },
    "nl": {
        "header": "De volgende tafel(s) zijn vandaag vrijgekomen:",
        "seats": "{available}/{total} beschikbaar",
        "venue": "{name}",
        "overflow": "...en nog {count} tafels: {url}",
        "test_prefix": "[Test] ",
    },
}

LANG_SEPARATOR = "\n\n---\n\n"