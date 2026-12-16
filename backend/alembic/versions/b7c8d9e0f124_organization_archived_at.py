"""Organisation archived_at timestamp.

Revision ID: b7c8d9e0f124
Revises: n9o0p1q2r345
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b7c8d9e0f124"
down_revision: Union[str, Sequence[str], None] = "n9o0p1q2r345"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("organizations", "archived_at")
