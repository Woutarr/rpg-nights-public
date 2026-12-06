"""Series optional location grants (room tables snapshot)

Revision ID: g2h3i4j5k678
Revises: f1a2b3c4d567
Create Date: 2026-03-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "g2h3i4j5k678"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d567"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_series",
        sa.Column(
            "locations_restricted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_table(
        "night_series_room_tables",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("series_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_table_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["room_table_id"], ["room_tables.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["series_id"], ["night_series.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "series_id", "room_table_id", name="uq_night_series_room_table"
        ),
    )


def downgrade() -> None:
    op.drop_table("night_series_room_tables")
    op.drop_column("night_series", "locations_restricted")