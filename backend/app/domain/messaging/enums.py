"""Enums for organisation messaging."""
from enum import Enum


class MessageType(str, Enum):
    OPEN_SEAT_DIGEST = "OPEN_SEAT_DIGEST"
    NEW_TABLES = "NEW_TABLES"
    CANCELLATIONS = "CANCELLATIONS"
    AVAILABLE_SESSIONS = "AVAILABLE_SESSIONS"
    DAY_BEFORE_REMINDER = "DAY_BEFORE_REMINDER"


class ScheduleCadence(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"


class MessageScheduleKind(str, Enum):
    """How send time / cadence apply for a message type."""

    DIGEST = "DIGEST"
    DAY_BEFORE = "DAY_BEFORE"


class MessageChannel(str, Enum):
    """Delivery channel; INTERNAL is the scheduler orchestration pass in PR 1."""

    INTERNAL = "INTERNAL"
    DISCORD = "DISCORD"
    WHATSAPP = "WHATSAPP"
    TELEGRAM = "TELEGRAM"
    MANUAL = "MANUAL"


class RunOutcome(str, Enum):
    SKIPPED_EMPTY = "SKIPPED_EMPTY"
    PREPARED = "PREPARED"
    SENT = "SENT"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    SKIPPED_CHANNEL = "SKIPPED_CHANNEL"


class IntegrationStatus(str, Enum):
    NOT_CONNECTED = "NOT_CONNECTED"
    CONNECTED = "CONNECTED"
    ERROR = "ERROR"
    NEEDS_ATTENTION = "NEEDS_ATTENTION"
    REVOKED = "REVOKED"