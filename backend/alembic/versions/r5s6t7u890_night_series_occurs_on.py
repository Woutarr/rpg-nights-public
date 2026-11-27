"""night_series_occurs_on

Revision ID: r5s6t7u890
Revises: q4r5s6t890
Create Date: 2026-11-05 12:00:00.000000

Add occurs_on for one-off club night series.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "r5s6t7u890"
down_revision: Union[str, Sequence[str], None] = "q4r5s6t890"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("night_series", sa.Column("occurs_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("night_series", "occurs_on")
