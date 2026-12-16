"""
Club night entities: venues, series, occurrences, sessions (night tables), bookings.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.shared.entity import (
    Base,
    NightBookingStatus,
    NightOccurrenceStatus,
    NightTableStatus,
    TimestampMixin,
    UUIDMixin,
)

if TYPE_CHECKING:
    from app.domain.organization.entity import Organization
    from app.domain.user.entity import User


class Venue(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "venues"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    organization: Mapped["Organization"] = relationship()
    rooms: Mapped[list["Room"]] = relationship(
        back_populates="venue", cascade="all, delete-orphan"
    )


class Room(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "rooms"

    venue_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("venues.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))

    venue: Mapped["Venue"] = relationship(back_populates="rooms")
    tables: Mapped[list["RoomTable"]] = relationship(
        back_populates="room", cascade="all, delete-orphan"
    )


class RoomTable(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "room_tables"

    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE")
    )
    label: Mapped[str] = mapped_column(String(50))
    max_players: Mapped[int] = mapped_column(Integer, nullable=False, default=6)

    room: Mapped["Room"] = relationship(back_populates="tables")


class GameSystem(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "game_systems"

    name: Mapped[str] = mapped_column(String(255))
    normalized_name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    image_media_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    image_external_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)

    aliases: Mapped[list["GameSystemAlias"]] = relationship(
        back_populates="game_system", cascade="all, delete-orphan"
    )


class GameSystemAlias(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "game_system_aliases"

    game_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("game_systems.id", ondelete="CASCADE")
    )
    normalized_alias: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    game_system: Mapped["GameSystem"] = relationship(back_populates="aliases")


class GameSystemImageProposalStatus:
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    DISMISSED = "DISMISSED"


class GameSystemImageProposal(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "game_system_image_proposals"
    __table_args__ = (
        Index(
            "uq_game_system_image_proposals_pending_user",
            "game_system_id",
            "submitted_by_user_id",
            unique=True,
            postgresql_where="status = 'PENDING'",
        ),
    )

    game_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("game_systems.id", ondelete="CASCADE"), index=True
    )
    night_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_tables.id", ondelete="CASCADE")
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    image_media_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    image_external_url: Mapped[Optional[str]] = mapped_column(
        String(2048), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default=GameSystemImageProposalStatus.PENDING
    )

    game_system: Mapped["GameSystem"] = relationship()
    night_table: Mapped["NightTable"] = relationship()
    submitted_by: Mapped["User"] = relationship()


class NightSeries(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "night_series"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    local_start_time: Mapped[time] = mapped_column(Time)
    local_end_time: Mapped[time] = mapped_column(Time)
    frequency: Mapped[str] = mapped_column(String(20))
    weekday: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    day_of_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    occurs_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    starts_on: Mapped[date] = mapped_column(Date, default=date.today)
    week_of_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    waitlist_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    visible_occurrence_count: Mapped[int] = mapped_column(Integer, default=1)
    player_payments_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    min_age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    locations_restricted: Mapped[bool] = mapped_column(Boolean, default=False)
    # Set when a series with sessions is deleted; the row stays for history.
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    organization: Mapped["Organization"] = relationship()
    occurrences: Mapped[list["NightOccurrence"]] = relationship(
        back_populates="series", cascade="all, delete-orphan"
    )
    location_grants: Mapped[list["NightSeriesRoomTable"]] = relationship(
        back_populates="series", cascade="all, delete-orphan"
    )


class NightSeriesRoomTable(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "night_series_room_tables"
    __table_args__ = (
        UniqueConstraint(
            "series_id",
            "room_table_id",
            name="uq_night_series_room_table",
        ),
    )

    series_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_series.id", ondelete="CASCADE")
    )
    room_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("room_tables.id", ondelete="CASCADE")
    )

    series: Mapped["NightSeries"] = relationship(back_populates="location_grants")


class NightOccurrence(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "night_occurrences"
    __table_args__ = (
        UniqueConstraint("series_id", "starts_at", name="uq_night_occurrence_series_start"),
    )

    series_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_series.id", ondelete="CASCADE")
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(20), default=NightOccurrenceStatus.SCHEDULED.value
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    player_visibility: Mapped[str] = mapped_column(String(16), default="AUTO")

    series: Mapped["NightSeries"] = relationship(
        back_populates="occurrences", lazy="selectin"
    )
    sessions: Mapped[list["NightTable"]] = relationship(
        back_populates="occurrence", cascade="all, delete-orphan"
    )


class NightTable(Base, UUIDMixin, TimestampMixin):
    """A GM session proposal on one physical table for one night occurrence."""

    __tablename__ = "night_tables"
    __table_args__ = (
        Index(
            "ix_night_tables_active_occurrence_room_table",
            "occurrence_id",
            "room_table_id",
            unique=True,
            postgresql_where=(
                "status = 'PUBLISHED' "
                "AND occurrence_id IS NOT NULL "
                "AND room_table_id IS NOT NULL"
            ),
        ),
    )

    occurrence_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("night_occurrences.id", ondelete="CASCADE"), nullable=True
    )
    room_table_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("room_tables.id", ondelete="CASCADE"), nullable=True
    )
    game_system_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("game_systems.id", ondelete="RESTRICT"), nullable=True
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)
    min_age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_players: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_players: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_waitlist: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default=NightTableStatus.DRAFT.value
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    room_table_reserved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    close_credit_awarded: Mapped[bool] = mapped_column(Boolean, default=False)
    last_full_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    draft_roster_user_ids: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    image_media_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    image_external_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    status_before_cancel: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    cancel_cause: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    occurrence: Mapped["NightOccurrence"] = relationship(back_populates="sessions")
    bookings: Mapped[list["NightBooking"]] = relationship(back_populates="night_table")
    co_gms: Mapped[list["NightTableCoGm"]] = relationship(
        back_populates="night_table", cascade="all, delete-orphan"
    )


class NightTableCoGm(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "night_table_co_gms"
    __table_args__ = (
        UniqueConstraint(
            "night_table_id", "user_id", name="uq_night_table_co_gms_table_user"
        ),
    )

    night_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_tables.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    invited_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )

    night_table: Mapped["NightTable"] = relationship(back_populates="co_gms")


class SessionDiscussionPost(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "session_discussion_posts"

    night_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_tables.id", ondelete="CASCADE"), index=True
    )
    author_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    body: Mapped[str] = mapped_column(Text)


class SessionDiscussionMute(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "session_discussion_mutes"
    __table_args__ = (
        UniqueConstraint(
            "night_table_id", "user_id", name="uq_session_discussion_mutes_table_user"
        ),
    )

    night_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_tables.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    emails_enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class SessionDiscussionCursor(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "session_discussion_cursors"
    __table_args__ = (
        UniqueConstraint(
            "night_table_id",
            "user_id",
            name="uq_session_discussion_cursors_table_user",
        ),
    )

    night_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_tables.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_notified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class DiscussionDigestSweep(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "discussion_digest_sweeps"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "local_date",
            "local_hour",
            name="uq_discussion_digest_sweeps_org_slot",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    local_date: Mapped[date] = mapped_column(Date)
    local_hour: Mapped[int] = mapped_column(Integer)


class NightBooking(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "night_bookings"
    __table_args__ = (
        Index(
            "ix_night_bookings_active_user_table",
            "night_table_id",
            "user_id",
            unique=True,
            postgresql_where="status != 'CANCELLED'",
        ),
    )

    night_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_tables.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    status: Mapped[str] = mapped_column(
        String(20), default=NightBookingStatus.CONFIRMED.value
    )
    paid: Mapped[bool] = mapped_column(Boolean, default=False)
    no_show: Mapped[bool] = mapped_column(Boolean, default=False)
    status_before_cancel: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    cancel_cause: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    night_table: Mapped["NightTable"] = relationship(back_populates="bookings")


class NightSeriesSpotClosure(Base, UUIDMixin, TimestampMixin):
    """Series-level decision to close spots on one series when it overlaps another."""

    __tablename__ = "night_series_spot_closures"
    __table_args__ = (
        UniqueConstraint(
            "yielding_series_id",
            "kept_series_id",
            "venue_id",
            name="uq_night_spot_closure_yield_kept_venue",
        ),
        UniqueConstraint(
            "yielding_series_id",
            "kept_series_id",
            "room_id",
            name="uq_night_spot_closure_yield_kept_room",
        ),
        UniqueConstraint(
            "yielding_series_id",
            "kept_series_id",
            "room_table_id",
            name="uq_night_spot_closure_yield_kept_room_table",
        ),
    )

    yielding_series_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_series.id", ondelete="CASCADE"), index=True
    )
    kept_series_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_series.id", ondelete="CASCADE"), index=True
    )
    venue_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("venues.id", ondelete="CASCADE"), nullable=True
    )
    room_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=True
    )
    room_table_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("room_tables.id", ondelete="CASCADE"), nullable=True
    )

    yielding_series: Mapped["NightSeries"] = relationship(
        foreign_keys=[yielding_series_id]
    )
    kept_series: Mapped["NightSeries"] = relationship(foreign_keys=[kept_series_id])


class NightResourceBlock(Base, UUIDMixin, TimestampMixin):
    """Blocks a venue, room, or table for one night occurrence."""

    __tablename__ = "night_resource_blocks"
    __table_args__ = (
        UniqueConstraint(
            "occurrence_id", "venue_id", name="uq_night_block_occurrence_venue"
        ),
        UniqueConstraint(
            "occurrence_id", "room_id", name="uq_night_block_occurrence_room"
        ),
        UniqueConstraint(
            "occurrence_id",
            "room_table_id",
            name="uq_night_block_occurrence_room_table",
        ),
    )

    occurrence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("night_occurrences.id", ondelete="CASCADE"), index=True
    )
    venue_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("venues.id", ondelete="CASCADE"), nullable=True
    )
    room_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=True
    )
    room_table_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("room_tables.id", ondelete="CASCADE"), nullable=True
    )
    spot_closure_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("night_series_spot_closures.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    occurrence: Mapped["NightOccurrence"] = relationship()
    spot_closure: Mapped[Optional["NightSeriesSpotClosure"]] = relationship()
