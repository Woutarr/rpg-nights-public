"""draft_room_table_reserved_at

Revision ID: u8v9w0x123
Revises: t7u8v9w012
Create Date: 2026-11-10 11:30:00.000000

Draft physical-table hold timestamp for time-limited reservations.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "u8v9w0x123"
down_revision: Union[str, Sequence[str], None] = "t7u8v9w012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_tables",
        sa.Column("room_table_reserved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE night_tables SET room_table_reserved_at = updated_at "
            "WHERE status = 'DRAFT' AND room_table_id IS NOT NULL "
            "AND room_table_reserved_at IS NULL"
        )
    )


def downgrade() -> None:
    op.drop_column("night_tables", "room_table_reserved_at")
