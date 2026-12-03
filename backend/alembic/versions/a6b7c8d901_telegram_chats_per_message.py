"""Telegram chats table and per-message destination."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "a6b7c8d901"
down_revision: Union[str, Sequence[str], None] = "z5a6b7c890"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "org_telegram_chats",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(64), nullable=False),
        sa.Column("chat_id", sa.String(32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("organization_id", "label", name="uq_org_telegram_chat_label"),
    )
    op.create_index(
        "ix_org_telegram_chats_organization_id",
        "org_telegram_chats",
        ["organization_id"],
    )

    op.add_column(
        "org_message_schedules",
        sa.Column("telegram_chat_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_org_message_schedules_telegram_chat",
        "org_message_schedules",
        "org_telegram_chats",
        ["telegram_chat_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_org_message_schedules_telegram_chat",
        "org_message_schedules",
        type_="foreignkey",
    )
    op.drop_column("org_message_schedules", "telegram_chat_id")
    op.drop_index("ix_org_telegram_chats_organization_id", table_name="org_telegram_chats")
    op.drop_table("org_telegram_chats")