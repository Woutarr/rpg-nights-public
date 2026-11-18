"""night_table_lifecycle

Revision ID: s6t7u8v901
Revises: r5s6t7u890
Create Date: 2026-11-05 18:00:00.000000

Club night table lifecycle, GM role, store credits, booking paid flag.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "s6t7u8v901"
down_revision: Union[str, Sequence[str], None] = "r5s6t7u890"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        sa.text("UPDATE night_tables SET status = 'PUBLISHED' WHERE status = 'SUGGESTED'")
    )

    op.drop_index(
        "ix_night_tables_active_occurrence_room_table",
        table_name="night_tables",
    )

    op.alter_column(
        "night_tables",
        "occurrence_id",
        existing_type=sa.UUID(),
        nullable=True,
    )
    op.alter_column(
        "night_tables",
        "room_table_id",
        existing_type=sa.UUID(),
        nullable=True,
    )
    op.alter_column(
        "night_tables",
        "game_system_id",
        existing_type=sa.UUID(),
        nullable=True,
    )
    op.alter_column(
        "night_tables",
        "language",
        existing_type=sa.String(length=2),
        nullable=True,
    )
    op.alter_column(
        "night_tables",
        "max_players",
        existing_type=sa.Integer(),
        nullable=True,
    )

    op.add_column(
        "night_tables",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "night_tables",
        sa.Column(
            "close_credit_awarded",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    op.add_column(
        "night_bookings",
        sa.Column(
            "paid",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    op.add_column(
        "users",
        sa.Column(
            "store_credits",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )

    op.alter_column(
        "night_tables",
        "status",
        server_default="DRAFT",
    )

    op.create_index(
        "ix_night_tables_active_occurrence_room_table",
        "night_tables",
        ["occurrence_id", "room_table_id"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('DRAFT', 'PUBLISHED') "
            "AND occurrence_id IS NOT NULL "
            "AND room_table_id IS NOT NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_night_tables_active_occurrence_room_table",
        table_name="night_tables",
    )

    op.execute(
        sa.text(
            "UPDATE night_tables SET status = 'SUGGESTED' "
            "WHERE status IN ('DRAFT', 'PUBLISHED', 'SESSION_COMPLETED', 'COMPLETED', 'ARCHIVED')"
        )
    )

    op.alter_column("night_tables", "status", server_default="SUGGESTED")

    op.drop_column("users", "store_credits")
    op.drop_column("night_bookings", "paid")
    op.drop_column("night_tables", "close_credit_awarded")
    op.drop_column("night_tables", "cancelled_at")

    op.alter_column("night_tables", "max_players", nullable=False)
    op.alter_column("night_tables", "language", nullable=False)
    op.alter_column("night_tables", "game_system_id", nullable=False)
    op.alter_column("night_tables", "room_table_id", nullable=False)
    op.alter_column("night_tables", "occurrence_id", nullable=False)

    op.create_index(
        "ix_night_tables_active_occurrence_room_table",
        "night_tables",
        ["occurrence_id", "room_table_id"],
        unique=True,
        postgresql_where=sa.text("status = 'SUGGESTED'"),
    )
