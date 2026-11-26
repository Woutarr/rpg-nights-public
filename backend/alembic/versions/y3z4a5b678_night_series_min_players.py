"""drop proposal_close_hours_before; add night_tables.min_players

Revision ID: y3z4a5b678
Revises: y2z3a4b567
Create Date: 2026-03-23

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "y3z4a5b678"
down_revision: Union[str, Sequence[str], None] = "y2z3a4b567"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("night_series", "proposal_close_hours_before")
    op.add_column("night_tables", sa.Column("min_players", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("night_tables", "min_players")
    op.add_column(
        "night_series",
        sa.Column("proposal_close_hours_before", sa.Integer(), nullable=True),
    )