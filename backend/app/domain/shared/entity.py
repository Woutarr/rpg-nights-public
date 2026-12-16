"""
Shared domain entities: Base class, mixins, and enums.
"""
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


class TimestampMixin:
    """Mixin providing created_at and updated_at timestamps."""
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # server_default keeps inserts from sending NULL to the tables whose
    # migration declares this column NOT NULL.
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=True,
    )


class UUIDMixin:
    """Mixin providing a UUID primary key."""
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class OrganizationMembershipRole(str, Enum):
    """Role of a user within an organisation (club nights, org admin scope)."""
    ADMIN = "ADMIN"
    GM = "GM"
    MEMBER = "MEMBER"


class GlobalRole(str, Enum):
    """Platform-wide roles for users."""
    SUPER_ADMIN = "SUPER_ADMIN"
    USER = "USER"


class GameComplexity(str, Enum):
    """Complexity level of a game."""
    BEGINNER = "BEGINNER"
    INTERMEDIATE = "INTERMEDIATE"
    EXPERT = "EXPERT"


class NightSeriesFrequency(str, Enum):
    """How often a club night series repeats."""
    WEEKLY = "WEEKLY"
    BIWEEKLY = "BIWEEKLY"
    MONTHLY = "MONTHLY"
    ONCE = "ONCE"


class NightCancelCause(str, Enum):
    """Why a table or booking was cancelled by the system or admin."""
    OCCURRENCE = "OCCURRENCE"
    RESOURCE_BLOCK = "RESOURCE_BLOCK"
    ADMIN = "ADMIN"


class NightOccurrenceStatus(str, Enum):
    """Status of a generated club night date."""
    SCHEDULED = "SCHEDULED"
    CANCELLED = "CANCELLED"


class NightOccurrencePlayerVisibility(str, Enum):
    """Whether a scheduled date is shown to players and GMs."""
    AUTO = "AUTO"
    OPEN = "OPEN"
    HIDDEN = "HIDDEN"


class NightTableStatus(str, Enum):
    """Status of a GM table on a club night."""
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    SESSION_COMPLETED = "SESSION_COMPLETED"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"
    CANCELLED = "CANCELLED"

    @classmethod
    def holds_seat(cls) -> tuple[str, ...]:
        """Statuses that reserve occurrence + room table when both are set."""
        return (cls.PUBLISHED.value,)


class NightTableCoGmStatus(str, Enum):
    """Co-GM invitation lifecycle on a night table."""

    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"


class NightBookingStatus(str, Enum):
    """Status of a player booking on a night table."""
    CONFIRMED = "CONFIRMED"
    WAITING_LIST = "WAITING_LIST"
    CANCELLED = "CANCELLED"