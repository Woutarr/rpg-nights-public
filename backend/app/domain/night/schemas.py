"""Pydantic schemas for club nights."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.shared.entity import (
    NightOccurrencePlayerVisibility,
    NightSeriesFrequency,
)


class VenueCreate(BaseModel):
    organization_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    address: Optional[str] = Field(None, max_length=500)


class VenueRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    address: Optional[str] = None


class VenueUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    address: Optional[str] = Field(None, max_length=500)


class RoomCreate(BaseModel):
    venue_id: UUID
    name: str = Field(..., min_length=1, max_length=255)


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    venue_id: UUID
    name: str


class RoomUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)


class RoomTableCreate(BaseModel):
    room_id: UUID
    label: str = Field(..., min_length=1, max_length=50)
    max_players: int = Field(default=6, ge=1, le=20)


class RoomTableUpdate(BaseModel):
    label: Optional[str] = Field(None, min_length=1, max_length=50)
    max_players: Optional[int] = Field(None, ge=1, le=20)


class RoomTableRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    room_id: UUID
    label: str
    max_players: int = 6


class SeriesOverlapResolution(BaseModel):
    action: Literal["close_own", "close_other"]
    other_series_id: UUID


class NightSeriesCreate(BaseModel):
    organization_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    local_start_time: time
    local_end_time: time
    frequency: NightSeriesFrequency
    weekday: Optional[int] = Field(None, ge=0, le=6)
    day_of_month: Optional[int] = Field(None, ge=1, le=31)
    week_of_month: Optional[int] = Field(None, ge=-1, le=4)
    anchor_date: Optional[date] = None
    occurs_on: Optional[date] = None
    waitlist_enabled: bool = True
    visible_occurrence_count: int = Field(default=1, ge=1, le=4)
    player_payments_enabled: bool = True
    min_age: Optional[int] = Field(None, ge=0, le=99)
    max_age: Optional[int] = Field(None, ge=0, le=99)
    room_table_ids: Optional[list[UUID]] = None
    overlap_resolution: Optional[SeriesOverlapResolution] = None

    @model_validator(mode="after")
    def validate_age_band(self) -> NightSeriesCreate:
        if (
            self.min_age is not None
            and self.max_age is not None
            and self.min_age > self.max_age
        ):
            raise ValueError("min_age cannot exceed max_age")
        return self

    @model_validator(mode="after")
    def validate_recurrence_fields(self) -> NightSeriesCreate:
        if self.frequency == NightSeriesFrequency.WEEKLY:
            if self.weekday is None:
                raise ValueError("weekday is required for weekly series")
        elif self.frequency == NightSeriesFrequency.BIWEEKLY:
            if self.weekday is None or self.anchor_date is None:
                raise ValueError("weekday and anchor_date are required for biweekly series")
            if self.anchor_date.weekday() != self.weekday:
                raise ValueError("anchor_date must fall on the series weekday")
        elif self.frequency == NightSeriesFrequency.MONTHLY:
            if self.week_of_month is not None:
                if self.weekday is None:
                    raise ValueError("weekday is required for monthly nth-weekday series")
            elif self.day_of_month is None:
                raise ValueError("day_of_month or week_of_month is required for monthly series")
        elif self.frequency == NightSeriesFrequency.ONCE:
            if self.occurs_on is None:
                raise ValueError("occurs_on is required for one-off series")
        return self


class NightSeriesUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    local_start_time: Optional[time] = None
    local_end_time: Optional[time] = None
    frequency: Optional[NightSeriesFrequency] = None
    weekday: Optional[int] = Field(None, ge=0, le=6)
    day_of_month: Optional[int] = Field(None, ge=1, le=31)
    occurs_on: Optional[date] = None
    anchor_date: Optional[date] = None
    week_of_month: Optional[int] = Field(None, ge=-1, le=4)
    waitlist_enabled: Optional[bool] = None
    visible_occurrence_count: Optional[int] = Field(None, ge=1, le=4)
    player_payments_enabled: Optional[bool] = None
    min_age: Optional[int] = Field(None, ge=0, le=99)
    max_age: Optional[int] = Field(None, ge=0, le=99)
    room_table_ids: Optional[list[UUID]] = None
    overlap_resolution: Optional[SeriesOverlapResolution] = None


class SeriesScheduleConflictsResponse(BaseModel):
    conflicts: list[dict] = Field(default_factory=list)


class NightSeriesRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    local_start_time: time
    local_end_time: time
    frequency: str
    weekday: Optional[int] = None
    day_of_month: Optional[int] = None
    occurs_on: Optional[date] = None
    anchor_date: Optional[date] = None
    week_of_month: Optional[int] = None
    waitlist_enabled: bool = True
    visible_occurrence_count: int = 1
    player_payments_enabled: bool = True
    min_age: Optional[int] = None
    max_age: Optional[int] = None
    locations_restricted: bool = False
    room_table_ids: Optional[list[UUID]] = None


class NightOccurrenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    series_id: UUID
    organization_id: UUID
    organization_timezone: str
    starts_at: datetime
    ends_at: datetime
    status: str
    bookable: bool = True
    player_visibility: str = NightOccurrencePlayerVisibility.AUTO.value
    series_min_age: Optional[int] = None
    series_max_age: Optional[int] = None
    series_room_table_ids: Optional[list[UUID]] = None


class NightOccurrencePlayerVisibilityUpdate(BaseModel):
    player_visibility: NightOccurrencePlayerVisibility


class NightOccurrenceRestoreResult(BaseModel):
    occurrence_id: UUID
    skipped_table_ids: list[UUID] = Field(default_factory=list)
    restored_booking_count: int = 0


class NightResourceBlockCreate(BaseModel):
    occurrence_id: UUID
    venue_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    room_table_id: Optional[UUID] = None


class NightResourceBlockRead(BaseModel):
    id: UUID
    occurrence_id: UUID
    venue_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    room_table_id: Optional[UUID] = None


class NightResourceBlockCreateResponse(BaseModel):
    block: NightResourceBlockRead
    tables_cancelled: int = 0


class NightResourceBlockDeleteResponse(BaseModel):
    tables_restored: int = 0
    restored_booking_count: int = 0
    skipped_table_ids: list[UUID] = Field(default_factory=list)


class NightBlockedResourcesRead(BaseModel):
    venue_ids: list[UUID] = Field(default_factory=list)
    room_ids: list[UUID] = Field(default_factory=list)
    room_table_ids: list[UUID] = Field(default_factory=list)


class GameSystemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    image_url: Optional[str] = None
    image_external_url: Optional[str] = None


def _validate_catalog_image_url(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if trimmed.startswith("/") and not trimmed.startswith("//"):
        return trimmed
    if trimmed.startswith("https://") or trimmed.startswith("http://"):
        return trimmed
    raise ValueError("Image URL must be http(s) or an app-relative path starting with /")


class GameSystemExternalImageUpdate(BaseModel):
    image_url: Optional[str] = Field(None, max_length=2048)

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: Optional[str]) -> Optional[str]:
        return _validate_catalog_image_url(value)


class NightTableExternalImageUpdate(BaseModel):
    image_url: Optional[str] = Field(None, max_length=2048)
    suggest_as_default: bool = False

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: Optional[str]) -> Optional[str]:
        return _validate_catalog_image_url(value)


class GameSystemImageProposalRead(BaseModel):
    id: UUID
    image_url: Optional[str] = None
    submitted_by_user_id: UUID
    submitted_by_display_name: str
    night_table_id: UUID
    created_at: datetime


class GameSystemAdminRead(GameSystemRead):
    pending_image_proposals: list[GameSystemImageProposalRead] = Field(
        default_factory=list
    )


class GameSystemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class GameSystemMergeRequest(BaseModel):
    source_id: UUID
    target_id: UUID


class NightTablePlayerRead(BaseModel):
    user_id: UUID
    display_name: str
    avatar_url: Optional[str] = None


class NightTableCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    publish: bool = False
    occurrence_id: Optional[UUID] = None
    room_table_id: Optional[UUID] = None
    game_system_name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    language: Optional[Literal["nl", "en"]] = None
    min_age: Optional[int] = Field(None, ge=0, le=99)
    max_age: Optional[int] = Field(None, ge=0, le=99)
    min_players: Optional[int] = Field(None, ge=1, le=20)
    max_players: Optional[int] = Field(None, ge=1, le=20)
    max_waitlist: Optional[int] = Field(None, ge=0, le=100)
    draft_roster_user_ids: list[UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_publish_fields(self) -> NightTableCreate:
        if (
            self.min_players is not None
            and self.max_players is not None
            and self.min_players > self.max_players
        ):
            raise ValueError("min_players cannot exceed max_players")
        if (
            self.min_age is not None
            and self.max_age is not None
            and self.min_age > self.max_age
        ):
            raise ValueError("min_age cannot exceed max_age")
        if not self.publish:
            return self
        missing = []
        if self.occurrence_id is None:
            missing.append("occurrence_id")
        if self.room_table_id is None:
            missing.append("room_table_id")
        if not self.game_system_name:
            missing.append("game_system_name")
        if self.language is None:
            missing.append("language")
        if self.max_players is None:
            missing.append("max_players")
        if missing:
            raise ValueError(
                f"Publishing requires: {', '.join(missing)}"
            )
        return self


class NightTableUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    occurrence_id: Optional[UUID] = None
    room_table_id: Optional[UUID] = None
    game_system_name: Optional[str] = Field(None, min_length=1, max_length=255)
    language: Optional[Literal["nl", "en"]] = None
    min_age: Optional[int] = Field(None, ge=0, le=99)
    max_age: Optional[int] = Field(None, ge=0, le=99)
    min_players: Optional[int] = Field(None, ge=1, le=20)
    max_players: Optional[int] = Field(None, ge=1, le=20)
    max_waitlist: Optional[int] = Field(None, ge=0, le=100)
    draft_roster_user_ids: Optional[list[UUID]] = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> NightTableUpdate:
        if not self.model_dump(exclude_unset=True):
            raise ValueError("At least one field must be provided")
        if (
            self.min_players is not None
            and self.max_players is not None
            and self.min_players > self.max_players
        ):
            raise ValueError("min_players cannot exceed max_players")
        if (
            self.min_age is not None
            and self.max_age is not None
            and self.min_age > self.max_age
        ):
            raise ValueError("min_age cannot exceed max_age")
        return self


class NightBookingPaymentItem(BaseModel):
    booking_id: UUID
    paid: bool = False
    no_show: bool = False

    @model_validator(mode="after")
    def settlement_exclusive(self) -> "NightBookingPaymentItem":
        if self.paid and self.no_show:
            raise ValueError("paid and no_show cannot both be true")
        return self


class NightTableCloseRequest(BaseModel):
    payments: list[NightBookingPaymentItem] = Field(default_factory=list)


class NightTableAdminStatusRequest(BaseModel):
    status: str


class NightTableAdminBookingRead(BaseModel):
    id: UUID
    user_id: UUID
    display_name: str
    status: str
    paid: bool


class NightTableAdminRead(BaseModel):
    id: UUID
    title: str
    status: str
    host_user_id: UUID
    host_name: str
    host_store_credits: int
    organization_id: Optional[UUID] = None
    organization_name: Optional[str] = None
    occurrence_starts_at: Optional[datetime] = None
    venue_path: Optional[str] = None
    game_system_name: Optional[str] = None
    confirmed_count: int = 0
    paid_count: int = 0
    cancelled_at: Optional[datetime] = None
    can_restore: bool = False


class NightTableParticipantRead(BaseModel):
    user_id: UUID
    display_name: str
    avatar_url: Optional[str] = None


class NightTableCoGmRead(BaseModel):
    user_id: UUID
    status: str
    display_name: str
    avatar_url: Optional[str] = None


class NightTableCoGmInviteRead(BaseModel):
    night_table_id: UUID
    user_id: UUID
    status: str
    table_title: Optional[str] = None


class NightTableCoGmInviteCreate(BaseModel):
    user_id: UUID


class SessionDiscussionPostCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)


class SessionDiscussionPostRead(BaseModel):
    id: UUID
    night_table_id: UUID
    author_user_id: UUID
    author_display_name: str
    author_avatar_url: Optional[str] = None
    body: str
    created_at: datetime


class SessionDiscussionMuteUpdate(BaseModel):
    muted: bool


class SessionDiscussionRead(BaseModel):
    night_table_id: UUID
    posts: list[SessionDiscussionPostRead] = Field(default_factory=list)
    can_post: bool = False
    read_only: bool = False
    discussion_email_muted: bool = False
    can_access: bool = True


class NightTableRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    occurrence_id: Optional[UUID] = None
    room_table_id: Optional[UUID] = None
    game_system_id: Optional[UUID] = None
    game_system_name: Optional[str] = None
    game_system_image_url: Optional[str] = None
    table_image_url: Optional[str] = None
    table_image_external_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    created_by_user_id: UUID
    title: str
    description: Optional[str] = None
    language: Optional[str] = None
    min_age: Optional[int] = None
    max_age: Optional[int] = None
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    room_table_max_players: Optional[int] = None
    status: str
    cancelled_at: Optional[datetime] = None
    confirmed_count: int = 0
    waitlist_count: int = 0
    waitlist_enabled: bool = True
    max_waitlist: Optional[int] = None
    organization_id: Optional[UUID] = None
    organization_timezone: Optional[str] = None
    occurrence_starts_at: Optional[datetime] = None
    occurrence_ends_at: Optional[datetime] = None
    venue_path: Optional[str] = None
    host: Optional[NightTableParticipantRead] = None
    co_gms: Optional[list[NightTableCoGmRead]] = None
    confirmed_players: Optional[list[NightTableParticipantRead]] = None
    waitlist_players: Optional[list[NightTableParticipantRead]] = None
    draft_roster_user_ids: list[UUID] = Field(default_factory=list)
    draft_roster_players: Optional[list[NightTablePlayerRead]] = None


class NightHistoryCopyRequest(BaseModel):
    occurrence_id: UUID
    user_ids: list[UUID] = Field(default_factory=list)


class NightBookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    night_table_id: UUID
    user_id: UUID
    status: str
    paid: bool = False


class MyNightBookingRead(BaseModel):
    id: UUID
    night_table_id: UUID
    status: str
    paid: bool
    player_payments_enabled: bool = True
    table_title: str
    occurrence_starts_at: datetime
    occurrence_ends_at: datetime
    organization_id: UUID
    organization_name: str
    organization_slug: str
    organization_timezone: str


class PaginatedNightTableAdminResponse(BaseModel):
    items: list[NightTableAdminRead]
    total: int


class NightHistoryItemRead(BaseModel):
    id: UUID
    title: str
    status: str
    organization_id: UUID
    organization_name: str
    organization_timezone: str
    occurrence_starts_at: datetime
    occurrence_ends_at: datetime
    game_system_name: Optional[str] = None
    venue_path: Optional[str] = None
    host_name: str
    confirmed_count: int = 0
    viewer_role: Literal["PLAYER", "HOST"]


class NightHistoryParticipantRead(BaseModel):
    user_id: UUID
    display_name: str
    paid: Optional[bool] = None
    no_show: Optional[bool] = None
    booking_id: Optional[UUID] = None


class NightHistoryDetailRead(NightHistoryItemRead):
    player_payments_enabled: bool = True
    description: Optional[str] = None
    language: Optional[str] = None
    min_age: Optional[int] = None
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    host: NightHistoryParticipantRead
    confirmed_players: list[NightHistoryParticipantRead] = Field(default_factory=list)
    can_restore: bool = False
    status_before_cancel: Optional[str] = None


class NightHistoryAdminRead(NightHistoryItemRead):
    host_user_id: UUID
    paid_count: int = 0
    player_payments_enabled: bool = True
    can_restore: bool = False


class PaginatedNightHistoryResponse(BaseModel):
    items: list[NightHistoryItemRead]
    total: int


class PaginatedNightHistoryAdminResponse(BaseModel):
    items: list[NightHistoryAdminRead]
    total: int


class VenuePathRead(BaseModel):
    organization: str
    venue: str
    room: str
    table_label: str


class NightPaymentCollectorPlayerRead(BaseModel):
    booking_id: UUID
    display_name: str
    paid: bool
    no_show: bool = False


class NightPaymentCollectorSessionRead(BaseModel):
    night_table_id: UUID
    title: str
    host_name: str
    status: str
    confirmed_count: int
    paid_count: int
    players: list[NightPaymentCollectorPlayerRead] = Field(default_factory=list)


class NightPaymentDateOptionRead(BaseModel):
    date: date
    starts_at: datetime


class NightPaymentsNightRead(BaseModel):
    organization_id: UUID
    organization_timezone: str
    date: date
    dates: list[NightPaymentDateOptionRead] = Field(default_factory=list)
    sessions: list[NightPaymentCollectorSessionRead] = Field(default_factory=list)


class NightPaymentsTableUpdateRead(BaseModel):
    night_table_id: UUID
    status: str
    paid_count: int
    confirmed_count: int
    players: list[NightPaymentCollectorPlayerRead] = Field(default_factory=list)
