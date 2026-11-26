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