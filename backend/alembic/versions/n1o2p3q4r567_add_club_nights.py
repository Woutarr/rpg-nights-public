"""add_club_nights

Revision ID: n1o2p3q4r567
Revises: m4n5o6p7q890
Create Date: 2026-03-26 12:00:00.000000

Club nights: venues, series, occurrences, sittings, tables, bookings, game systems.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision: str = "n1o2p3q4r567"
down_revision: Union[str, Sequence[str], None] = "m4n5o6p7q890"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # if_not_exists: safe when tables were created earlier without alembic_version bump
    op.create_table(
        "cities",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False, server_default="NL"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_table(
        "locations",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("city_id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["city_id"], ["cities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_table(
        "rooms",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_table(
        "room_tables",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("room_id", UUID(as_uuid=True), nullable=False),
        sa.Column("label", sa.String(length=50), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_table(
        "game_systems",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_name"),
        if_not_exists=True,
    )
    op.create_index(
        "ix_game_systems_normalized_name",
        "game_systems",
        ["normalized_name"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "game_system_aliases",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("game_system_id", UUID(as_uuid=True), nullable=False),
        sa.Column("normalized_alias", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["game_system_id"], ["game_systems.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_alias"),
        if_not_exists=True,
    )
    op.create_index(
        "ix_game_system_aliases_normalized_alias",
        "game_system_aliases",
        ["normalized_alias"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "night_series",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="Europe/Amsterdam"),
        sa.Column("local_start_time", sa.Time(), nullable=False),
        sa.Column("local_end_time", sa.Time(), nullable=False),
        sa.Column("recurrence", JSONB(), nullable=False),
        sa.Column("default_location_id", UUID(as_uuid=True), nullable=True),
        sa.Column("open_weeks", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("moderation_required", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("proposal_close_hours_before", sa.Integer(), nullable=True),
        sa.Column("sittings_template", JSONB(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["default_location_id"], ["locations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_table(
        "night_occurrences",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("series_id", UUID(as_uuid=True), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="SCHEDULED"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["series_id"], ["night_series.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("series_id", "starts_at", name="uq_night_occurrence_series_start"),
        if_not_exists=True,
    )
    op.create_table(
        "night_sittings",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("occurrence_id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["occurrence_id"], ["night_occurrences.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_table(
        "night_tables",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("night_sitting_id", UUID(as_uuid=True), nullable=False),
        sa.Column("room_table_id", UUID(as_uuid=True), nullable=False),
        sa.Column("game_system_id", UUID(as_uuid=True), nullable=False),
        sa.Column("created_by_user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("language", sa.String(length=2), nullable=False),
        sa.Column("min_age", sa.Integer(), nullable=True),
        sa.Column("max_players", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="SUGGESTED"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["game_system_id"], ["game_systems.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["night_sitting_id"], ["night_sittings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["room_table_id"], ["room_tables.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        "ix_night_tables_active_sitting_room_table",
        "night_tables",
        ["night_sitting_id", "room_table_id"],
        unique=True,
        postgresql_where=sa.text("status = 'SUGGESTED'"),
        if_not_exists=True,
    )
    op.create_table(
        "night_bookings",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("night_table_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="CONFIRMED"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["night_table_id"], ["night_tables.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        "ix_night_bookings_active_user_table",
        "night_bookings",
        ["night_table_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("status != 'CANCELLED'"),
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_night_bookings_active_user_table", table_name="night_bookings", if_exists=True)
    op.drop_table("night_bookings", if_exists=True)
    op.drop_index("ix_night_tables_active_sitting_room_table", table_name="night_tables", if_exists=True)
    op.drop_table("night_tables", if_exists=True)
    op.drop_table("night_sittings", if_exists=True)
    op.drop_table("night_occurrences", if_exists=True)
    op.drop_table("night_series", if_exists=True)
    op.drop_index("ix_game_system_aliases_normalized_alias", table_name="game_system_aliases", if_exists=True)
    op.drop_table("game_system_aliases", if_exists=True)
    op.drop_index("ix_game_systems_normalized_name", table_name="game_systems", if_exists=True)
    op.drop_table("game_systems", if_exists=True)
    op.drop_table("room_tables", if_exists=True)
    op.drop_table("rooms", if_exists=True)
    op.drop_table("locations", if_exists=True)
    op.drop_table("cities", if_exists=True)
