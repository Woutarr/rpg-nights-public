"""sessions avatars age discussions co-gms venue max_players

Revision ID: f1a2b3c4d567
Revises: e0f1a2b345
Create Date: 2026-03-28

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f1a2b3c4d567"
down_revision: Union[str, Sequence[str], None] = "e0f1a2b345"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("avatar_media_id", postgresql.UUID(as_uuid=True), nullable=True),
    )

    op.add_column("night_series", sa.Column("min_age", sa.Integer(), nullable=True))
    op.add_column("night_series", sa.Column("max_age", sa.Integer(), nullable=True))

    op.add_column("night_tables", sa.Column("max_age", sa.Integer(), nullable=True))

    op.add_column(
        "room_tables",
        sa.Column("max_players", sa.Integer(), nullable=False, server_default="6"),
    )
    op.alter_column("room_tables", "max_players", server_default=None)

    op.execute(
        """
        UPDATE room_tables rt
        SET max_players = COALESCE(
            (
                SELECT MAX(nt.max_players)
                FROM night_tables nt
                WHERE nt.room_table_id = rt.id
                  AND nt.max_players IS NOT NULL
            ),
            6
        )
        """
    )

    op.create_table(
        "night_table_co_gms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "night_table_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("night_tables.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column(
            "invited_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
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
            "night_table_id", "user_id", name="uq_night_table_co_gms_table_user"
        ),
    )
    op.create_index(
        "ix_night_table_co_gms_user_status",
        "night_table_co_gms",
        ["user_id", "status"],
    )

    op.create_table(
        "session_discussion_posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "night_table_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("night_tables.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "author_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("body", sa.Text(), nullable=False),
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
        "ix_session_discussion_posts_table_created",
        "session_discussion_posts",
        ["night_table_id", "created_at"],
    )

    op.create_table(
        "session_discussion_mutes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "night_table_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("night_tables.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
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
            "night_table_id", "user_id", name="uq_session_discussion_mutes_table_user"
        ),
    )


def downgrade() -> None:
    op.drop_table("session_discussion_mutes")
    op.drop_table("session_discussion_posts")
    op.drop_index("ix_night_table_co_gms_user_status", table_name="night_table_co_gms")
    op.drop_table("night_table_co_gms")
    op.drop_column("room_tables", "max_players")
    op.drop_column("night_tables", "max_age")
    op.drop_column("night_series", "max_age")
    op.drop_column("night_series", "min_age")
    op.drop_column("users", "avatar_media_id")