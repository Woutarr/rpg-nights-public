"""Discord channel dispatcher."""
from __future__ import annotations

from typing import List

from app.core.crypto import decrypt_secret
from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import MessageChannel
from app.infrastructure.discord_client import DiscordWebhookClient
from app.services.messaging.digest_renderer import render_open_seat_digest
from app.services.messaging.digest_types import OpenSeatDigest

DISCORD_CHAR_LIMIT = 2000


class DiscordDispatcher:
    channel = MessageChannel.DISCORD

    def __init__(self, client: DiscordWebhookClient | None = None) -> None:
        self._client = client or DiscordWebhookClient()

    def render(self, digest: OpenSeatDigest, languages: List[str]) -> List[str]:
        return render_open_seat_digest(
            digest,
            languages=languages,
            style="discord",
            char_limit=DISCORD_CHAR_LIMIT,
        )

    async def send_part(
        self,
        integration: OrgChannelIntegration,
        text: str,
    ) -> None:
        if not integration.secret_encrypted:
            raise ValueError("Discord webhook not configured")
        webhook_url = decrypt_secret(integration.secret_encrypted)
        await self._client.send_content(webhook_url, text)

    def can_send(self, integration: OrgChannelIntegration) -> bool:
        return bool(integration.secret_encrypted)

    @property
    def part_delay_seconds(self) -> float:
        return 0.0