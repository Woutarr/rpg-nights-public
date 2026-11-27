"""waitlist_enabled on night_series; max_waitlist on night_tables

Revision ID: z4a5b6c789
Revises: y3z4a5b678
Create Date: 2026-11-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "z4a5b6c789"
down_revision: Union[str, Sequence[str], None] = "y3z4a5b678"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_series",
        sa.Column(
            "waitlist_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "night_tables",
        sa.Column("max_waitlist", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("night_tables", "max_waitlist")
    op.drop_column("night_series", "waitlist_enabled")