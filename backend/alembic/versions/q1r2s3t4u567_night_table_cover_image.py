"""Night table cover image columns.

Revision ID: q1r2s3t4u567
Revises: a1b2c3d4e567
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "q1r2s3t4u567"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e567"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_tables",
        sa.Column("image_media_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "night_tables",
        sa.Column("image_external_url", sa.String(length=2048), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("night_tables", "image_external_url")
    op.drop_column("night_tables", "image_media_id")