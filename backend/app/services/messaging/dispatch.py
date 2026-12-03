"""Channel dispatch registry for organisation messaging."""
from __future__ import annotations

from typing import Dict, List, Protocol

from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import MessageChannel
from app.services.messaging.digest_types import OrgMessageDigest


class ChannelDispatcher(Protocol):
    channel: MessageChannel

    def render(self, digest: OrgMessageDigest, languages: List[str]) -> List[str]:
        """Render digest into one or more outbound message parts."""

    async def send_part(
        self,
        integration: OrgChannelIntegration,
        text: str,
    ) -> None:
        """Deliver a single rendered part using the org integration."""

    def can_send(self, integration: OrgChannelIntegration) -> bool:
        """Return False to skip dispatch without retry (optional)."""

    @property
    def part_delay_seconds(self) -> float:
        """Delay between parts; 0 for channels that do not pace."""


_REGISTRY: Dict[MessageChannel, ChannelDispatcher] = {}


def register_dispatcher(dispatcher: ChannelDispatcher) -> None:
    _REGISTRY[dispatcher.channel] = dispatcher


def get_dispatcher(channel: MessageChannel) -> ChannelDispatcher | None:
    return _REGISTRY.get(channel)


def get_dispatchers() -> List[ChannelDispatcher]:
    return list(_REGISTRY.values())


def clear_dispatchers() -> None:
    """Reset registry (tests only)."""
    _REGISTRY.clear()