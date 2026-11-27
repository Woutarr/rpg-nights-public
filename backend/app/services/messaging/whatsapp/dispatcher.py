"""WhatsApp channel dispatcher (Baileys sidecar)."""
from __future__ import annotations

from typing import List

from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import IntegrationStatus, MessageChannel
from app.infrastructure.whatsapp_client import WhatsAppSidecarClient
from app.services.messaging.digest_renderer import render_open_seat_digest
from app.services.messaging.digest_types import OpenSeatDigest
from app.services.messaging.dispatch_target import DispatchTarget

WHATSAPP_CHAR_LIMIT = 4096


class WhatsAppDispatcher:
    channel = MessageChannel.WHATSAPP

    def __init__(self, client: WhatsAppSidecarClient | None = None) -> None:
        self._client = client or WhatsAppSidecarClient()

    @property
    def part_delay_seconds(self) -> float:
        return 3.0

    def render(self, digest: OpenSeatDigest, languages: List[str]) -> List[str]:
        return render_open_seat_digest(
            digest,
            languages=languages,
            style="whatsapp",
            char_limit=WHATSAPP_CHAR_LIMIT,
        )

    def can_send(
        self,
        integration: OrgChannelIntegration,
        *,
        target: DispatchTarget | None = None,
    ) -> bool:
        if not integration.secret_encrypted:
            return False
        if integration.status != IntegrationStatus.CONNECTED.value:
            return False
        return bool(target and target.whatsapp_group_jid)

    async def send_part(
        self,
        integration: OrgChannelIntegration,
        text: str,
        *,
        target: DispatchTarget | None = None,
    ) -> None:
        jid = target.whatsapp_group_jid if target else None
        if not jid:
            raise ValueError("WhatsApp group not configured")
        await self._client.send_message(
            str(integration.organization_id),
            jid=jid,
            text=text,
        )