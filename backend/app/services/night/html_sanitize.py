"""Sanitize HTML stored on night table descriptions."""
from __future__ import annotations

from typing import Optional

import bleach

ALLOWED_TAGS = ["p", "br", "strong", "em", "ul", "ol", "li", "a", "img"]
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel"],
    "img": ["src", "alt", "title"],
}


def sanitize_night_table_description(html: Optional[str]) -> Optional[str]:
    if html is None:
        return None
    stripped = html.strip()
    if not stripped:
        return None
    cleaned = bleach.clean(
        stripped,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=["http", "https"],
        strip=True,
    )
    return cleaned or None
