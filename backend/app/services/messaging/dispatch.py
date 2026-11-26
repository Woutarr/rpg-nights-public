"""Channel dispatch registry for organisation messaging."""
from __future__ import annotations

from typing import List, Protocol

from app.domain.messaging.enums import MessageChannel


class ChannelDispatcher(Protocol):
    channel: MessageChannel

    async def send_parts(
        self,
        organization_id: str,
        parts: List[str],
        *,
        is_test: bool = False,
    ) -> None:
        """Deliver rendered message parts to the channel."""


_REGISTRY: List[ChannelDispatcher] = []


def register_dispatcher(dispatcher: ChannelDispatcher) -> None:
    _REGISTRY.append(dispatcher)


def get_dispatchers() -> List[ChannelDispatcher]:
    return list(_REGISTRY)


def clear_dispatchers() -> None:
    """Reset registry (tests only)."""
    _REGISTRY.clear()