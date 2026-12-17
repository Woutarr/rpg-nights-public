"""Organisation messaging schedule and run audit entities."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Any, Optional

import sqlalchemy as sa
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, Time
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
    cadence: Mapped[str] = mapped_column(String(16), default="daily")
    send_weekday: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    local_send_time: Mapped[time] = mapped_column(Time, default=time(15, 0))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    channels: Mapped[list] = mapped_column(JSONB, default=list)
    languages: Mapped[list] = mapped_column(JSONB, default=list)
    discord_webhook_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("org_discord_webhooks.id", ondelete="SET NULL"),
        nullable=True,
    )
    whatsapp_group_jid: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    whatsapp_group_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    telegram_chat_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("org_telegram_chats.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    organization: Mapped["Organization"] = relationship()
    updated_by_user: Mapped[Optional["User"]] = relationship()
    discord_webhook: Mapped[Optional["OrgDiscordWebhook"]] = relationship(
        foreign_keys=[discord_webhook_id]
    )
    telegram_chat: Mapped[Optional["OrgTelegramChat"]] = relationship(
        foreign_keys=[telegram_chat_id]
    )


class OrgDiscordWebhook(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "org_discord_webhooks"
    __table_args__ = (
        sa.UniqueConstraint("organization_id", "label", name="uq_org_discord_webhook_label"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    label: Mapped[str] = mapped_column(String(64))
    secret_encrypted: Mapped[str] = mapped_column(Text)

    organization: Mapped["Organization"] = relationship()


class OrgTelegramChat(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "org_telegram_chats"
    __table_args__ = (
        sa.UniqueConstraint("organization_id", "label", name="uq_org_telegram_chat_label"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    label: Mapped[str] = mapped_column(String(64))
    chat_id: Mapped[str] = mapped_column(String(32))

    organization: Mapped["Organization"] = relationship()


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
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    parts: Mapped[Optional[list[Any]]] = mapped_column(JSONB, nullable=True)
    parts_sent: Mapped[int] = mapped_column(Integer, default=0)
    is_test: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.false()
    )

    organization: Mapped["Organization"] = relationship()


class OrgChannelIntegration(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "org_channel_integrations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    channel: Mapped[str] = mapped_column(String(32))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    secret_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="NOT_CONNECTED")
    last_success_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_error_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    configured_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    configured_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    organization: Mapped["Organization"] = relationship()
    configured_by_user: Mapped[Optional["User"]] = relationship()


class WhatsappAuthKey(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "whatsapp_auth_keys"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    category: Mapped[str] = mapped_column(String(64))
    key_id: Mapped[str] = mapped_column(String(128))
    value_encrypted: Mapped[str] = mapped_column(Text)

    organization: Mapped["Organization"] = relationship()