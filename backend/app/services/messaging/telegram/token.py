"""Telegram bot token validation and masking."""
from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]+$")
_CHAT_ID_RE = re.compile(r"^-?\d+$")


def validate_bot_token(token: str) -> bool:
    token = token.strip()
    return bool(token and _TOKEN_RE.match(token))


def validate_chat_id(chat_id: str) -> bool:
    chat_id = chat_id.strip()
    return bool(chat_id and _CHAT_ID_RE.match(chat_id))


def mask_bot_token(token: str) -> str:
    """Return bot id and last four characters of the secret segment."""
    token = token.strip()
    if ":" not in token:
        return "…"
    bot_id, secret = token.split(":", 1)
    if len(secret) <= 4:
        return f"{bot_id}:…"
    return f"{bot_id}:…{secret[-4:]}"