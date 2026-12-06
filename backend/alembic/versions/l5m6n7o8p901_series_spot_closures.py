"""night_series_spot_closures and resource block spot_closure_id."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "l5m6n7o8p901"
down_revision: Union[str, Sequence[str], None] = "k4l5m6n7o890"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "night_series_spot_closures",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "yielding_series_id",
            UUID(as_uuid=True),
            sa.ForeignKey("night_series.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "kept_series_id",
            UUID(as_uuid=True),
            sa.ForeignKey("night_series.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "venue_id",
            UUID(as_uuid=True),
            sa.ForeignKey("venues.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "room_id",
            UUID(as_uuid=True),
            sa.ForeignKey("rooms.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "room_table_id",
            UUID(as_uuid=True),
            sa.ForeignKey("room_tables.id", ondelete="CASCADE"),
            nullable=True,
        ),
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
        sa.UniqueConstraint(
            "yielding_series_id",
            "kept_series_id",
            "venue_id",
            name="uq_night_spot_closure_yield_kept_venue",
        ),
        sa.UniqueConstraint(
            "yielding_series_id",
            "kept_series_id",
            "room_id",
            name="uq_night_spot_closure_yield_kept_room",
        ),
        sa.UniqueConstraint(
            "yielding_series_id",
            "kept_series_id",
            "room_table_id",
            name="uq_night_spot_closure_yield_kept_room_table",
        ),
    )
    op.create_index(
        "ix_night_series_spot_closures_yielding_series_id",
        "night_series_spot_closures",
        ["yielding_series_id"],
    )
    op.create_index(
        "ix_night_series_spot_closures_kept_series_id",
        "night_series_spot_closures",
        ["kept_series_id"],
    )
    op.add_column(
        "night_resource_blocks",
        sa.Column(
            "spot_closure_id",
            UUID(as_uuid=True),
            sa.ForeignKey("night_series_spot_closures.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_night_resource_blocks_spot_closure_id",
        "night_resource_blocks",
        ["spot_closure_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_night_resource_blocks_spot_closure_id",
        table_name="night_resource_blocks",
    )
    op.drop_column("night_resource_blocks", "spot_closure_id")
    op.drop_index(
        "ix_night_series_spot_closures_kept_series_id",
        table_name="night_series_spot_closures",
    )
    op.drop_index(
        "ix_night_series_spot_closures_yielding_series_id",
        table_name="night_series_spot_closures",
    )
    op.drop_table("night_series_spot_closures")