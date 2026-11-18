"""drop room_tables.capacity

Revision ID: x1y2z3a456
Revises: w0x1y234a
Create Date: 2026-03-23

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "x1y2z3a456"
down_revision: Union[str, Sequence[str], None] = "w0x1y234a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("room_tables", "capacity")


def downgrade() -> None:
    op.add_column(
        "room_tables",
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="6"),
    )
    op.alter_column("room_tables", "capacity", server_default=None)