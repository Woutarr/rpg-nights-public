"""game_system_image_proposals for host-suggested catalog covers."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "k4l5m6n7o890"
down_revision: Union[str, Sequence[str], None] = "j3k4l5m6n789"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "game_system_image_proposals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "game_system_id",
            UUID(as_uuid=True),
            sa.ForeignKey("game_systems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "night_table_id",
            UUID(as_uuid=True),
            sa.ForeignKey("night_tables.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "submitted_by_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("image_media_id", UUID(as_uuid=True), nullable=True),
        sa.Column("image_external_url", sa.String(length=2048), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_game_system_image_proposals_game_system_id",
        "game_system_image_proposals",
        ["game_system_id"],
    )
    op.create_index(
        "uq_game_system_image_proposals_pending_user",
        "game_system_image_proposals",
        ["game_system_id", "submitted_by_user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_game_system_image_proposals_pending_user",
        table_name="game_system_image_proposals",
    )
    op.drop_index(
        "ix_game_system_image_proposals_game_system_id",
        table_name="game_system_image_proposals",
    )
    op.drop_table("game_system_image_proposals")