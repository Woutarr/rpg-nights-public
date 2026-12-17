"""Flag messaging runs created by admin test sends.

Revision ID: d9e0f1a2b346
Revises: c8d9e0f1a235
Create Date: 2026-12-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d9e0f1a2b346"
down_revision: Union[str, Sequence[str], None] = "c8d9e0f1a235"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "org_message_runs",
        sa.Column(
            "is_test", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("org_message_runs", "is_test")
