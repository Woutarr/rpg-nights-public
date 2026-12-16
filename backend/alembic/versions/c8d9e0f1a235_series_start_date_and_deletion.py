"""Night series start date and soft deletion; drop biweekly anchor date.

Revision ID: c8d9e0f1a235
Revises: b7c8d9e0f124
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c8d9e0f1a235"
down_revision: Union[str, Sequence[str], None] = "b7c8d9e0f124"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("night_series", sa.Column("starts_on", sa.Date(), nullable=True))
    op.add_column(
        "night_series",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute("UPDATE night_series SET starts_on = created_at::date")
    # Biweekly series keep their week: start on the first anchor-phase date
    # on or after the creation date.
    op.execute(
        "UPDATE night_series SET starts_on = "
        "starts_on + (((anchor_date - starts_on) % 14) + 14) % 14 "
        "WHERE frequency = 'BIWEEKLY' AND anchor_date IS NOT NULL"
    )
    op.alter_column("night_series", "starts_on", nullable=False)
    op.drop_column("night_series", "anchor_date")


def downgrade() -> None:
    op.add_column("night_series", sa.Column("anchor_date", sa.Date(), nullable=True))
    # First series weekday on or after the start date (Python weekday: Monday=0).
    op.execute(
        "UPDATE night_series SET anchor_date = starts_on + "
        "((weekday - (EXTRACT(ISODOW FROM starts_on)::int - 1) + 7) % 7) "
        "WHERE frequency = 'BIWEEKLY'"
    )
    op.drop_column("night_series", "deleted_at")
    op.drop_column("night_series", "starts_on")
