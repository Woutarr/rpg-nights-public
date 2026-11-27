"""HTTP client for Discord incoming webhooks."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Optional

import httpx


class DiscordWebhookError(Exception):
    """Discord rejected or failed to accept the webhook payload."""

    def __init__(self, message: str, *, retry_after: Optional[float] = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


@dataclass
class DiscordWebhookClient:
    transport: Optional[httpx.AsyncBaseTransport] = None
    timeout: float = 30.0

    async def send_content(self, webhook_url: str, content: str) -> None:
        url = f"{webhook_url}?wait=true"
        payload: dict[str, Any] = {
            "content": content,
            "allowed_mentions": {"parse": []},
            "flags": 4,
        }
        async with httpx.AsyncClient(
            transport=self.transport,
            timeout=self.timeout,
        ) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
        if response.status_code in (200, 204):
            return
        if response.status_code == 404:
            raise DiscordWebhookError("Webhook not found (deleted or invalid)")
        if response.status_code in (401, 403):
            raise DiscordWebhookError("Webhook forbidden or channel removed")
        if response.status_code == 429:
            retry_after = None
            try:
                body = response.json()
                retry_after = float(body.get("retry_after", 0))
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
            raise DiscordWebhookError(
                "Discord rate limited",
                retry_after=retry_after,
            )
        if response.status_code >= 500:
            raise DiscordWebhookError(f"Discord server error ({response.status_code})")
        raise DiscordWebhookError(
            f"Discord webhook failed ({response.status_code}): {response.text[:200]}"
        )