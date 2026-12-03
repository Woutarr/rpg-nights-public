"""Night horizon, resource blocks, recurrence fields, GM credit per session.

Revision ID: p0q1r2s3t456
Revises: o9p0q1r2s345
Create Date: 2026-11-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "p0q1r2s3t456"
down_revision: Union[str, Sequence[str], None] = "o9p0q1r2s345"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "upcoming_occurrences_open",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    op.add_column(
        "organizations",
        sa.Column(
            "gm_credit_per_session",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )

    op.add_column(
        "night_series",
        sa.Column("anchor_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "night_series",
        sa.Column("week_of_month", sa.Integer(), nullable=True),
    )
    op.drop_column("night_series", "open_weeks")
    op.drop_column("night_series", "moderation_required")

    op.add_column(
        "night_tables",
        sa.Column("status_before_cancel", sa.String(20), nullable=True),
    )
    op.add_column(
        "night_tables",
        sa.Column("cancel_cause", sa.String(32), nullable=True),
    )

    op.add_column(
        "night_bookings",
        sa.Column("status_before_cancel", sa.String(20), nullable=True),
    )
    op.add_column(
        "night_bookings",
        sa.Column("cancel_cause", sa.String(32), nullable=True),
    )

    op.create_table(
        "night_resource_blocks",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "occurrence_id",
            sa.UUID(),
            sa.ForeignKey("night_occurrences.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "venue_id",
            sa.UUID(),
            sa.ForeignKey("venues.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "room_id",
            sa.UUID(),
            sa.ForeignKey("rooms.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "room_table_id",
            sa.UUID(),
            sa.ForeignKey("room_tables.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "occurrence_id",
            "venue_id",
            name="uq_night_block_occurrence_venue",
        ),
        sa.UniqueConstraint(
            "occurrence_id",
            "room_id",
            name="uq_night_block_occurrence_room",
        ),
        sa.UniqueConstraint(
            "occurrence_id",
            "room_table_id",
            name="uq_night_block_occurrence_room_table",
        ),
    )
    op.create_index(
        "ix_night_resource_blocks_occurrence_id",
        "night_resource_blocks",
        ["occurrence_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_night_resource_blocks_occurrence_id", "night_resource_blocks")
    op.drop_table("night_resource_blocks")

    op.drop_column("night_bookings", "cancel_cause")
    op.drop_column("night_bookings", "status_before_cancel")
    op.drop_column("night_tables", "cancel_cause")
    op.drop_column("night_tables", "status_before_cancel")

    op.add_column(
        "night_series",
        sa.Column(
            "moderation_required",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )
    op.add_column(
        "night_series",
        sa.Column("open_weeks", sa.Integer(), nullable=False, server_default="4"),
    )
    op.drop_column("night_series", "week_of_month")
    op.drop_column("night_series", "anchor_date")

    op.drop_column("organizations", "gm_credit_per_session")
    op.drop_column("organizations", "upcoming_occurrences_open")