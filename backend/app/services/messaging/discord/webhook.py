"""Discord webhook URL validation and masking."""
from __future__ import annotations

import re
from typing import Optional

_WEBHOOK_RE = re.compile(
    r"^https://"
    r"(?:discord\.com|discordapp\.com|ptb\.discord\.com|canary\.discord\.com)"
    r"/api/webhooks/(?P<id>\d+)/(?P<token>[\w-]+)$"
)


def validate_webhook_url(url: str) -> bool:
    return _WEBHOOK_RE.match(url.strip()) is not None


def mask_webhook_url(url: str) -> Optional[str]:
    match = _WEBHOOK_RE.match(url.strip())
    if not match:
        return None
    webhook_id = match.group("id")
    tail = webhook_id[-4:] if len(webhook_id) >= 4 else webhook_id
    return f"https://discord.com/api/webhooks/••••{tail}/••••"