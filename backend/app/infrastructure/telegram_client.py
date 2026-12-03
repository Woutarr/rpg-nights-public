"""HTTP client for Telegram Bot API."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Optional

import httpx

TELEGRAM_API_BASE = "https://api.telegram.org"


class TelegramBotError(Exception):
    """Telegram rejected or failed to accept the request."""

    def __init__(self, message: str, *, retry_after: Optional[float] = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


@dataclass
class TelegramBotClient:
    transport: Optional[httpx.AsyncBaseTransport] = None
    timeout: float = 30.0

    async def _post(self, token: str, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{TELEGRAM_API_BASE}/bot{token}/{method}"
        async with httpx.AsyncClient(
            transport=self.transport,
            timeout=self.timeout,
        ) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
        if response.status_code == 429:
            retry_after = None
            try:
                body = response.json()
                params = body.get("parameters") or {}
                retry_after = float(params.get("retry_after", 0))
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
            raise TelegramBotError("Telegram rate limited", retry_after=retry_after)
        try:
            body = response.json()
        except json.JSONDecodeError:
            raise TelegramBotError(f"Telegram API error ({response.status_code})")
        if not body.get("ok"):
            description = str(body.get("description", "Unknown Telegram error"))
            if response.status_code in (401, 403):
                raise TelegramBotError("Telegram bot unauthorized or forbidden")
            if response.status_code == 400:
                raise TelegramBotError(description)
            if response.status_code >= 500:
                raise TelegramBotError(f"Telegram server error ({response.status_code})")
            raise TelegramBotError(description)
        result = body.get("result")
        if not isinstance(result, dict):
            raise TelegramBotError("Unexpected Telegram API response")
        return result

    async def get_me(self, token: str) -> dict[str, Any]:
        return await self._post(token, "getMe", {})

    async def get_chat(self, token: str, chat_id: str) -> dict[str, Any]:
        return await self._post(token, "getChat", {"chat_id": chat_id})

    async def send_message(self, token: str, chat_id: str, text: str) -> None:
        await self._post(
            token,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
        )