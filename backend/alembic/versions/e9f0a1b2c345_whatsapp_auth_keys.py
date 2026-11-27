"""WhatsApp auth key storage for Baileys signal state."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "e9f0a1b2c345"
down_revision: Union[str, None] = "d8e9f0b234"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_auth_keys",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("key_id", sa.String(128), nullable=False),
        sa.Column("value_encrypted", sa.Text(), nullable=False),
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
            "organization_id",
            "category",
            "key_id",
            name="uq_whatsapp_auth_keys_org_category_key",
        ),
    )
    op.create_index(
        "ix_whatsapp_auth_keys_organization_id",
        "whatsapp_auth_keys",
        ["organization_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_whatsapp_auth_keys_organization_id", table_name="whatsapp_auth_keys")
    op.drop_table("whatsapp_auth_keys")