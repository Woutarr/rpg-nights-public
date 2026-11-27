"""Add image_external_url to game_systems."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "k5l6m7n8p901"
down_revision: Union[str, None] = "j4k5l6m7n890"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "game_systems",
        sa.Column("image_external_url", sa.String(2048), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("game_systems", "image_external_url")