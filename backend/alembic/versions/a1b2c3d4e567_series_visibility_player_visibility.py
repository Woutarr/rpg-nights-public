"""Series visible count and per-occurrence player visibility; drop org horizon.

Revision ID: a1b2c3d4e567
Revises: p0q1r2s3t456
Create Date: 2026-12-01

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e567"
down_revision: Union[str, Sequence[str], None] = "p0q1r2s3t456"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_series",
        sa.Column(
            "visible_occurrence_count",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    op.execute(
        """
        UPDATE night_series AS ns
        SET visible_occurrence_count = LEAST(4, GREATEST(1, COALESCE(o.upcoming_occurrences_open, 1)))
        FROM organizations AS o
        WHERE o.id = ns.organization_id
        """
    )
    op.alter_column("night_series", "visible_occurrence_count", server_default=None)

    op.add_column(
        "night_occurrences",
        sa.Column(
            "player_visibility",
            sa.String(length=16),
            nullable=False,
            server_default="AUTO",
        ),
    )
    op.alter_column("night_occurrences", "player_visibility", server_default=None)

    op.drop_column("organizations", "upcoming_occurrences_open")


def downgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "upcoming_occurrences_open",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    op.alter_column("organizations", "upcoming_occurrences_open", server_default=None)
    op.drop_column("night_occurrences", "player_visibility")
    op.drop_column("night_series", "visible_occurrence_count")