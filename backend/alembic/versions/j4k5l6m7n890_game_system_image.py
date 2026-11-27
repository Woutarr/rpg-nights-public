"""Add image_media_id to game_systems."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "j4k5l6m7n890"
down_revision: Union[str, None] = "i3j4k5l6m789"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "game_systems",
        sa.Column("image_media_id", UUID(as_uuid=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("game_systems", "image_media_id")