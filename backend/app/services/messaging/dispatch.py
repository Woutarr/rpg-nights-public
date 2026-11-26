"""Channel dispatch registry for organisation messaging."""
from __future__ import annotations

from typing import Dict, List, Protocol

from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import MessageChannel
from app.services.messaging.digest_types import OpenSeatDigest


class ChannelDispatcher(Protocol):
    channel: MessageChannel

    def render(self, digest: OpenSeatDigest, languages: List[str]) -> List[str]:
        """Render digest into one or more outbound message parts."""

    async def send_part(
        self,
        integration: OrgChannelIntegration,
        text: str,
    ) -> None:
        """Deliver a single rendered part using the org integration."""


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