"""Pydantic schemas for organisation messaging API."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class MessageScheduleRead(BaseModel):
    message_type: str
    label_key: str
    description_key: str
    schedule_kind: str
    cadence_configurable: bool
    cadence: str
    send_weekday: Optional[int] = None
    enabled: bool
    local_send_time: time
    channels: List[str]
    languages: List[str]
    discord_webhook_id: Optional[UUID] = None
    whatsapp_group_jid: Optional[str] = None
    whatsapp_group_name: Optional[str] = None
    telegram_chat_id: Optional[UUID] = None
    timezone: str
    updated_by_user_id: Optional[UUID] = None
    last_run_outcome: Optional[str] = None
    last_run_date: Optional[date] = None


class MessageScheduleUpdate(BaseModel):
    enabled: Optional[bool] = None
    local_send_time: Optional[time] = None
    cadence: Optional[str] = None
    send_weekday: Optional[int] = None
    channels: Optional[List[str]] = None
    languages: Optional[List[str]] = None
    discord_webhook_id: Optional[UUID] = None
    whatsapp_group_jid: Optional[str] = None
    telegram_chat_id: Optional[UUID] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "MessageScheduleUpdate":
        if not self.model_dump(exclude_unset=True):
            raise ValueError("At least one field must be provided")
        return self


class DigestPreviewRead(BaseModel):
    target_date: Optional[date] = None
    parts: List[str] = Field(default_factory=list)
    table_count: int = 0
    empty: bool = True
    window_start: Optional[datetime] = None
    window_end: Optional[datetime] = None


class DiscordWebhookRead(BaseModel):
    id: UUID
    label: str
    masked_url: Optional[str] = None


class DiscordWebhookCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=64)
    webhook_url: str = Field(..., min_length=1, max_length=2048)


class DiscordIntegrationRead(BaseModel):
    enabled: bool
    status: str
    has_webhook: bool
    webhook_count: int = 0
    masked_webhook: Optional[str] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    last_error_at: Optional[datetime] = None
    configured_by_user_id: Optional[UUID] = None
    configured_by_name: Optional[str] = None
    configured_at: Optional[datetime] = None


class DiscordIntegrationUpdate(BaseModel):
    enabled: Optional[bool] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "DiscordIntegrationUpdate":
        if not self.model_dump(exclude_unset=True):
            raise ValueError("At least one field must be provided")
        return self


class DiscordTestRequest(BaseModel):
    webhook_id: Optional[UUID] = None


class DiscordTestResult(BaseModel):
    ok: bool
    error: Optional[str] = None


class TelegramChatRead(BaseModel):
    id: UUID
    label: str
    chat_id: str


class TelegramChatCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=64)
    chat_id: str = Field(..., min_length=1, max_length=32)


class TelegramIntegrationRead(BaseModel):
    enabled: bool
    status: str
    has_bot_token: bool
    chat_count: int = 0
    masked_bot_token: Optional[str] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    last_error_at: Optional[datetime] = None
    configured_by_user_id: Optional[UUID] = None
    configured_by_name: Optional[str] = None
    configured_at: Optional[datetime] = None


class TelegramIntegrationUpdate(BaseModel):
    enabled: Optional[bool] = None
    bot_token: Optional[str] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "TelegramIntegrationUpdate":
        if not self.model_dump(exclude_unset=True):
            raise ValueError("At least one field must be provided")
        return self


class TelegramTestRequest(BaseModel):
    chat_id: Optional[UUID] = None


class TelegramTestResult(BaseModel):
    ok: bool
    error: Optional[str] = None


class WhatsAppIntegrationRead(BaseModel):
    enabled: bool
    status: str
    ui_status: str
    disclosure_acknowledged: bool
    disclosure_ack_at: Optional[str] = None
    phone_number: Optional[str] = None
    group_jid: Optional[str] = None
    group_name: Optional[str] = None
    community_jid: Optional[str] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    last_error_at: Optional[datetime] = None
    configured_by_user_id: Optional[UUID] = None
    configured_at: Optional[datetime] = None
    masked_phone: Optional[str] = None
    linked_by_name: Optional[str] = None
    setup_requested_at: Optional[str] = None
    setup_requested_by_name: Optional[str] = None
    override_opted_out: bool = False


class WhatsAppIntegrationUpdate(BaseModel):
    enabled: Optional[bool] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "WhatsAppIntegrationUpdate":
        if not self.model_dump(exclude_unset=True):
            raise ValueError("At least one field must be provided")
        return self


class WhatsAppLinkStart(BaseModel):
    method: str = Field(pattern="^(qr|pairing)$")
    phone: Optional[str] = None


class WhatsAppLinkStatus(BaseModel):
    state: str
    qr: Optional[str] = None
    pairing_code: Optional[str] = None
    phone: Optional[str] = None
    error: Optional[str] = None


class WhatsAppGroupCandidate(BaseModel):
    jid: str
    name: str
    isCommunityAnnounce: bool = False
    linkedParent: Optional[str] = None
    selfIsAdmin: bool = False
    participantCount: int = 0


class WhatsAppGroupList(BaseModel):
    auto_selected: Optional[WhatsAppGroupCandidate] = None
    candidates: List[WhatsAppGroupCandidate] = Field(default_factory=list)


class WhatsAppGroupSelect(BaseModel):
    group_jid: str
    group_name: Optional[str] = None
    community_jid: Optional[str] = None


class WhatsAppTestResult(BaseModel):
    ok: bool
    error: Optional[str] = None


class MessagingAttentionItem(BaseModel):
    organization_id: UUID
    organization_name: str
    organization_slug: str
    channel: str
    status: str
    attention_type: str = "NEEDS_ATTENTION"
    last_error: Optional[str] = None
    last_error_at: Optional[datetime] = None


class MessagingOverviewRow(BaseModel):
    organization_id: UUID
    organization_name: str
    organization_slug: str
    timezone: str
    whatsapp_ui_status: str
    whatsapp_masked_phone: Optional[str] = None
    whatsapp_linked_by: Optional[str] = None
    discord_status: str
    discord_enabled: bool
    last_digest_date: Optional[date] = None
    last_digest_outcome: Optional[str] = None
    last_channel_error: Optional[str] = None


class WhatsAppAdminTargetUpdate(BaseModel):
    group_jid: Optional[str] = None
    group_name: Optional[str] = None
    community_jid: Optional[str] = None
    local_send_time: Optional[time] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "WhatsAppAdminTargetUpdate":
        if not self.model_dump(exclude_unset=True):
            raise ValueError("At least one field must be provided")
        return self


class MessageRunRead(BaseModel):
    id: UUID
    message_type: str
    channel: Optional[str] = None
    run_local_date: date
    window_start: datetime
    window_end: datetime
    table_ids: List[str]
    outcome: str
    error: Optional[str] = None
    created_at: datetime
    parts: List[str] = []
    parts_sent: int = 0
    attempts: int = 0
    next_attempt_at: Optional[datetime] = None
    is_test: bool = False

    model_config = {"from_attributes": True}

    @field_validator("table_ids", mode="before")
    @classmethod
    def coerce_table_ids(cls, value: object) -> List[str]:
        if value is None:
            return []
        return [str(item) for item in value]

    @field_validator("parts", mode="before")
    @classmethod
    def coerce_parts(cls, value: object) -> List[str]:
        if value is None:
            return []
        return [str(item) for item in value]

    @field_validator("parts_sent", "attempts", mode="before")
    @classmethod
    def coerce_counts(cls, value: object) -> int:
        return int(value or 0)


class MessageRunPage(BaseModel):
    items: List[MessageRunRead]
    total: int
    organization_timezone: str
