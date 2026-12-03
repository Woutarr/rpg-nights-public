"""Add night_tables.draft_roster_user_ids

Revision ID: o9p0q1r2s345
Revises: n8o9p0q1r234
Create Date: 2026-11-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "o9p0q1r2s345"
down_revision: Union[str, Sequence[str], None] = "n8o9p0q1r234"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_tables",
        sa.Column(
            "draft_roster_user_ids",
            JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("night_tables", "draft_roster_user_ids")