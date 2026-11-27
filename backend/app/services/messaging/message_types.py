"""Registry of organisation message types and their builders."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from typing import Callable, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.enums import MessageType
from app.services.messaging.digest_builder import OpenSeatDigestBuilder


@dataclass(frozen=True)
class MessageTypeDefinition:
    message_type: MessageType
    label_key: str
    description_key: str
    default_send_time: time
    build_digest: Callable


def _open_seat_builder(db: AsyncSession):
    return OpenSeatDigestBuilder(db)


MESSAGE_TYPE_REGISTRY: Dict[MessageType, MessageTypeDefinition] = {
    MessageType.OPEN_SEAT_DIGEST: MessageTypeDefinition(
        message_type=MessageType.OPEN_SEAT_DIGEST,
        label_key="openSeatDigest",
        description_key="openSeatDigestDescription",
        default_send_time=time(15, 0),
        build_digest=_open_seat_builder,
    ),
}


def registered_message_types() -> List[MessageType]:
    return list(MESSAGE_TYPE_REGISTRY.keys())


def get_message_definition(message_type: MessageType) -> Optional[MessageTypeDefinition]:
    return MESSAGE_TYPE_REGISTRY.get(message_type)