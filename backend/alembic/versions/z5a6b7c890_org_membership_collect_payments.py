"""Organisation membership can_collect_payments flag.

Revision ID: z5a6b7c890
Revises: q1r2s3t4u567
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "z5a6b7c890"
down_revision: Union[str, Sequence[str], None] = "q1r2s3t4u567"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organization_memberships",
        sa.Column(
            "can_collect_payments",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("organization_memberships", "can_collect_payments")