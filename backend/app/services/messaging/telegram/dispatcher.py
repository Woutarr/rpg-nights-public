"""Telegram channel dispatcher."""
from __future__ import annotations

from typing import List

from app.core.crypto import decrypt_secret
from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import MessageChannel
from app.infrastructure.telegram_client import TelegramBotClient
from app.services.messaging.digest_types import OrgMessageDigest
from app.services.messaging.message_renderer import render_org_message
from app.services.messaging.dispatch_target import DispatchTarget

TELEGRAM_CHAR_LIMIT = 4096


class TelegramDispatcher:
    channel = MessageChannel.TELEGRAM

    def __init__(self, client: TelegramBotClient | None = None) -> None:
        self._client = client or TelegramBotClient()

    def render(self, digest: OrgMessageDigest, languages: List[str]) -> List[str]:
        return render_org_message(
            digest,
            languages=languages,
            style="telegram",
            char_limit=TELEGRAM_CHAR_LIMIT,
        )

    async def send_part(
        self,
        integration: OrgChannelIntegration,
        text: str,
        *,
        target: DispatchTarget | None = None,
    ) -> None:
        if not integration.secret_encrypted:
            raise ValueError("Telegram bot token not configured")
        chat_id = target.telegram_chat_id if target else None
        if not chat_id:
            raise ValueError("Telegram chat not configured")
        token = decrypt_secret(integration.secret_encrypted)
        await self._client.send_message(token, chat_id, text)

    def can_send(
        self,
        integration: OrgChannelIntegration,
        *,
        target: DispatchTarget | None = None,
    ) -> bool:
        if not integration.enabled:
            return False
        return bool(
            integration.secret_encrypted
            and target
            and target.telegram_chat_id
        )

    @property
    def part_delay_seconds(self) -> float:
        return 0.5