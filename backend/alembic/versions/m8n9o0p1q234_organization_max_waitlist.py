"""organization max_waitlist default 99

Revision ID: m8n9o0p1q234
Revises: l5m6n7o8p901
Create Date: 2026-12-06
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "m8n9o0p1q234"
down_revision: Union[str, Sequence[str], None] = "l5m6n7o8p901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "max_waitlist",
            sa.Integer(),
            nullable=False,
            server_default="99",
        ),
    )


def downgrade() -> None:
    op.drop_column("organizations", "max_waitlist")