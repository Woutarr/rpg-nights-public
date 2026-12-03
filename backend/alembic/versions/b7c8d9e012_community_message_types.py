"""Community message schedules cadence; published_at and occurrence cancelled_at."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b7c8d9e012"
down_revision: Union[str, Sequence[str], None] = "a6b7c8d901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "org_message_schedules",
        sa.Column(
            "cadence",
            sa.String(length=16),
            nullable=False,
            server_default="daily",
        ),
    )
    op.add_column(
        "org_message_schedules",
        sa.Column("send_weekday", sa.Integer(), nullable=True),
    )
    op.add_column(
        "night_tables",
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "night_occurrences",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        """
        UPDATE night_tables
        SET published_at = updated_at
        WHERE status = 'PUBLISHED' AND published_at IS NULL
        """
    )
    op.execute(
        """
        UPDATE night_occurrences
        SET cancelled_at = updated_at
        WHERE status = 'CANCELLED' AND cancelled_at IS NULL
        """
    )


def downgrade() -> None:
    op.drop_column("night_occurrences", "cancelled_at")
    op.drop_column("night_tables", "published_at")
    op.drop_column("org_message_schedules", "send_weekday")
    op.drop_column("org_message_schedules", "cadence")