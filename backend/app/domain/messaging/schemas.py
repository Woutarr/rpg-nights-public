"""Pydantic schemas for organisation messaging API."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class MessagingSettingsRead(BaseModel):
    message_lang_en: bool
    message_lang_nl: bool
    local_send_time: time
    schedule_enabled: bool
    timezone: str
    updated_by_user_id: Optional[UUID] = None

    model_config = {"from_attributes": True}


class MessagingSettingsUpdate(BaseModel):
    message_lang_en: Optional[bool] = None
    message_lang_nl: Optional[bool] = None
    local_send_time: Optional[time] = None
    schedule_enabled: Optional[bool] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "MessagingSettingsUpdate":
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


class DiscordIntegrationRead(BaseModel):
    enabled: bool
    status: str
    has_webhook: bool
    masked_webhook: Optional[str] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    last_error_at: Optional[datetime] = None
    configured_by_user_id: Optional[UUID] = None
    configured_by_name: Optional[str] = None
    configured_at: Optional[datetime] = None


class DiscordIntegrationUpdate(BaseModel):
    webhook_url: Optional[str] = None
    enabled: Optional[bool] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "DiscordIntegrationUpdate":
        if not self.model_dump(exclude_unset=True):
            raise ValueError("At least one field must be provided")
        return self


class DiscordTestResult(BaseModel):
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
    last_error: Optional[str] = None
    last_error_at: Optional[datetime] = None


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

    model_config = {"from_attributes": True}

    @field_validator("table_ids", mode="before")
    @classmethod
    def coerce_table_ids(cls, value: object) -> List[str]:
        if value is None:
            return []
        return [str(item) for item in value]