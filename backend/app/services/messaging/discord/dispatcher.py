"""Discord channel dispatcher."""
from __future__ import annotations

from typing import List

from app.core.crypto import decrypt_secret
from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import MessageChannel
from app.infrastructure.discord_client import DiscordWebhookClient
from app.services.messaging.digest_types import OrgMessageDigest
from app.services.messaging.message_renderer import render_org_message
from app.services.messaging.dispatch_target import DispatchTarget

DISCORD_CHAR_LIMIT = 2000


class DiscordDispatcher:
    channel = MessageChannel.DISCORD

    def __init__(self, client: DiscordWebhookClient | None = None) -> None:
        self._client = client or DiscordWebhookClient()

    def render(self, digest: OrgMessageDigest, languages: List[str]) -> List[str]:
        return render_org_message(
            digest,
            digest,
            languages=languages,
            style="discord",
            char_limit=DISCORD_CHAR_LIMIT,
        )

    async def send_part(
        self,
        integration: OrgChannelIntegration,
        text: str,
        *,
        target: DispatchTarget | None = None,
    ) -> None:
        secret = target.discord_secret_encrypted if target else None
        if not secret:
            raise ValueError("Discord webhook not configured")
        webhook_url = decrypt_secret(secret)
        await self._client.send_content(webhook_url, text)

    def can_send(
        self,
        integration: OrgChannelIntegration,
        *,
        target: DispatchTarget | None = None,
    ) -> bool:
        if not integration.enabled:
            return False
        return bool(target and target.discord_secret_encrypted)

    @property
    def part_delay_seconds(self) -> float:
        return 0.0