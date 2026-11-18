"""published_only_seat_hold

Revision ID: t7u8v9w012
Revises: s6t7u8v901
Create Date: 2026-11-10 10:00:00.000000

Only published night tables reserve occurrence + room table uniqueness.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "t7u8v9w012"
down_revision: Union[str, Sequence[str], None] = "s6t7u8v901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index(
        "ix_night_tables_active_occurrence_room_table",
        table_name="night_tables",
    )
    op.create_index(
        "ix_night_tables_active_occurrence_room_table",
        "night_tables",
        ["occurrence_id", "room_table_id"],
        unique=True,
        postgresql_where=sa.text(
            "status = 'PUBLISHED' "
            "AND occurrence_id IS NOT NULL "
            "AND room_table_id IS NOT NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_night_tables_active_occurrence_room_table",
        table_name="night_tables",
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
