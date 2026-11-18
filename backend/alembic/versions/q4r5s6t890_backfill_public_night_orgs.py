"""backfill_public_night_orgs

Revision ID: q4r5s6t890
Revises: p3q4r5s6t789
Create Date: 2026-11-04 15:00:00.000000

Organisations that already run club nights stay visible after is_public is introduced.
"""
from typing import Sequence, Union

from alembic import op


revision: str = "q4r5s6t890"
down_revision: Union[str, Sequence[str], None] = "p3q4r5s6t789"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE organizations o
        SET is_public = true
        WHERE is_public = false
          AND EXISTS (
            SELECT 1 FROM night_series ns WHERE ns.organization_id = o.id
          )
        """
    )


def downgrade() -> None:
    pass
