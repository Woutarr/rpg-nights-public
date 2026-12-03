"""Registry of organisation message types and their builders."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from typing import Callable, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.enums import MessageScheduleKind, MessageType, ScheduleCadence
from app.services.messaging.message_builders import (
    AvailableSessionsDigestBuilder,
    CancellationsDigestBuilder,
    DayBeforeReminderBuilder,
    NewTablesDigestBuilder,
    OpenSeatDigestBuilder,
)


@dataclass(frozen=True)
class MessageTypeDefinition:
    message_type: MessageType
    label_key: str
    description_key: str
    default_send_time: time
    default_cadence: ScheduleCadence
    default_send_weekday: Optional[int]
    schedule_kind: MessageScheduleKind
    cadence_configurable: bool
    build_digest: Callable


def _open_seat_builder(db: AsyncSession):
    return OpenSeatDigestBuilder(db)


def _new_tables_builder(db: AsyncSession):
    return NewTablesDigestBuilder(db)


def _cancellations_builder(db: AsyncSession):
    return CancellationsDigestBuilder(db)


def _available_sessions_builder(db: AsyncSession):
    return AvailableSessionsDigestBuilder(db)


def _day_before_builder(db: AsyncSession):
    return DayBeforeReminderBuilder(db)


MESSAGE_TYPE_REGISTRY: Dict[MessageType, MessageTypeDefinition] = {
    MessageType.OPEN_SEAT_DIGEST: MessageTypeDefinition(
        message_type=MessageType.OPEN_SEAT_DIGEST,
        label_key="openSeatDigest",
        description_key="openSeatDigestDescription",
        default_send_time=time(15, 0),
        default_cadence=ScheduleCadence.DAILY,
        default_send_weekday=None,
        schedule_kind=MessageScheduleKind.DIGEST,
        cadence_configurable=True,
        build_digest=_open_seat_builder,
    ),
    MessageType.NEW_TABLES: MessageTypeDefinition(
        message_type=MessageType.NEW_TABLES,
        label_key="newTables",
        description_key="newTablesDescription",
        default_send_time=time(15, 0),
        default_cadence=ScheduleCadence.DAILY,
        default_send_weekday=None,
        schedule_kind=MessageScheduleKind.DIGEST,
        cadence_configurable=True,
        build_digest=_new_tables_builder,
    ),
    MessageType.CANCELLATIONS: MessageTypeDefinition(
        message_type=MessageType.CANCELLATIONS,
        label_key="cancellations",
        description_key="cancellationsDescription",
        default_send_time=time(15, 0),
        default_cadence=ScheduleCadence.DAILY,
        default_send_weekday=None,
        schedule_kind=MessageScheduleKind.DIGEST,
        cadence_configurable=True,
        build_digest=_cancellations_builder,
    ),
    MessageType.AVAILABLE_SESSIONS: MessageTypeDefinition(
        message_type=MessageType.AVAILABLE_SESSIONS,
        label_key="availableSessions",
        description_key="availableSessionsDescription",
        default_send_time=time(15, 0),
        default_cadence=ScheduleCadence.WEEKLY,
        default_send_weekday=0,
        schedule_kind=MessageScheduleKind.DIGEST,
        cadence_configurable=True,
        build_digest=_available_sessions_builder,
    ),
    MessageType.DAY_BEFORE_REMINDER: MessageTypeDefinition(
        message_type=MessageType.DAY_BEFORE_REMINDER,
        label_key="dayBeforeReminder",
        description_key="dayBeforeReminderDescription",
        default_send_time=time(15, 0),
        default_cadence=ScheduleCadence.DAILY,
        default_send_weekday=None,
        schedule_kind=MessageScheduleKind.DAY_BEFORE,
        cadence_configurable=False,
        build_digest=_day_before_builder,
    ),
}


def registered_message_types() -> List[MessageType]:
    return list(MESSAGE_TYPE_REGISTRY.keys())


def get_message_definition(message_type: MessageType) -> Optional[MessageTypeDefinition]:
    return MESSAGE_TYPE_REGISTRY.get(message_type)