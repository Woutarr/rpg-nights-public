"""Session event log API schemas (org admin)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class SessionEventEntryRead(BaseModel):
    id: UUID
    created_at: datetime
    action: str
    entity_type: str
    entity_id: UUID
    actor_name: str
    actor_user_id: Optional[UUID] = None
    player_name: Optional[str] = None
    table_title: Optional[str] = None
    occurrence_starts_at: Optional[datetime] = None
    status_before: Optional[str] = None
    status_after: Optional[str] = None
    cancel_cause: Optional[str] = None
    old_data: Optional[dict[str, Any]] = None
    new_data: Optional[dict[str, Any]] = None


class PaginatedSessionEventsResponse(BaseModel):
    items: list[SessionEventEntryRead]
    total: int


class SessionEventDailyBucketRead(BaseModel):
    day: date
    signups: int = 0
    cancellations: int = 0
    no_shows: int = 0
    status_changes: int = 0


class SessionEventWeeklyBucketRead(BaseModel):
    week_start: date
    signups: int = 0
    cancellations: int = 0
    no_shows: int = 0
    status_changes: int = 0


class SessionEventMonthlyBucketRead(BaseModel):
    month_start: date
    signups: int = 0
    cancellations: int = 0
    no_shows: int = 0
    status_changes: int = 0


class SessionEventPlayerRollupRead(BaseModel):
    player_user_id: UUID
    player_name: str
    signups: int = 0
    cancellations: int = 0
    no_shows: int = 0


class SessionEventSummaryRead(BaseModel):
    totals: dict[str, int]
    daily: list[SessionEventDailyBucketRead]
    weekly: list[SessionEventWeeklyBucketRead]
    monthly: list[SessionEventMonthlyBucketRead]
    players: list[SessionEventPlayerRollupRead]