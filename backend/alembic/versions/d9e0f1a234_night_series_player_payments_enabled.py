"""night_series player_payments_enabled."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d9e0f1a234"
down_revision: Union[str, Sequence[str], None] = "c8d9e0f123"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_series",
        sa.Column(
            "player_payments_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.alter_column("night_series", "player_payments_enabled", server_default=None)


def downgrade() -> None:
    op.drop_column("night_series", "player_payments_enabled")