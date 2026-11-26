"""Organisation messaging schedule and run audit entities."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Time, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.shared.entity import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.domain.organization.entity import Organization
    from app.domain.user.entity import User


class OrgMessageSchedule(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "org_message_schedules"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    message_type: Mapped[str] = mapped_column(String(32))
    local_send_time: Mapped[time] = mapped_column(Time, default=time(15, 0))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    organization: Mapped["Organization"] = relationship()
    updated_by_user: Mapped[Optional["User"]] = relationship()


class OrgMessageRun(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "org_message_runs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    message_type: Mapped[str] = mapped_column(String(32))
    channel: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    run_local_date: Mapped[date] = mapped_column(Date)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    table_ids: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    outcome: Mapped[str] = mapped_column(String(32))
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    organization: Mapped["Organization"] = relationship()