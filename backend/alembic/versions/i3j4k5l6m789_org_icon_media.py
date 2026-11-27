"""Add organizations.icon_media_id for org header icon."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "i3j4k5l6m789"
down_revision: Union[str, None] = "g1h2i3j4k567"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("icon_media_id", UUID(as_uuid=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("organizations", "icon_media_id")