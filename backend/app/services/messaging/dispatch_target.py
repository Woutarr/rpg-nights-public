"""Per-run destination for a messaging channel."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DispatchTarget:
    discord_secret_encrypted: str | None = None
    whatsapp_group_jid: str | None = None
    telegram_chat_id: str | None = None