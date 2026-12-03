"""GM credits: org toggle, stores, ledger, redemptions

Revision ID: m7n8o9p0q123
Revises: l6m7n8o9p012
Create Date: 2026-11-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "m7n8o9p0q123"
down_revision: Union[str, Sequence[str], None] = "l6m7n8o9p012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "gm_credits_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )

    op.create_table(
        "gm_credit_stores",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("url", sa.String(2048), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_gm_credit_stores_organization_id",
        "gm_credit_stores",
        ["organization_id"],
    )

    op.create_table(
        "gm_credit_ledger_entries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entry_type", sa.String(20), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column(
            "night_table_id",
            UUID(as_uuid=True),
            sa.ForeignKey("night_tables.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_gm_credit_ledger_entries_organization_id",
        "gm_credit_ledger_entries",
        ["organization_id"],
    )
    op.create_index(
        "ix_gm_credit_ledger_entries_user_id",
        "gm_credit_ledger_entries",
        ["user_id"],
    )

    op.create_table(
        "gm_credit_redemptions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "store_id",
            UUID(as_uuid=True),
            sa.ForeignKey("gm_credit_stores.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "accepted_by_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "completed_by_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "rejected_by_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_gm_credit_redemptions_organization_id",
        "gm_credit_redemptions",
        ["organization_id"],
    )
    op.create_index(
        "ix_gm_credit_redemptions_user_id",
        "gm_credit_redemptions",
        ["user_id"],
    )

    conn = op.get_bind()
    # Migrate users.store_credits to ledger when user has exactly one host-capable org membership
    conn.execute(
        sa.text(
            """
            INSERT INTO gm_credit_ledger_entries (
                id, organization_id, user_id, entry_type, amount, night_table_id, created_at
            )
            SELECT
                gen_random_uuid(),
                om.organization_id,
                u.id,
                'MIGRATION',
                u.store_credits,
                NULL,
                NOW()
            FROM users u
            JOIN organization_memberships om ON om.user_id = u.id
                AND om.role IN ('ADMIN', 'GM')
            WHERE u.store_credits > 0
              AND (
                SELECT COUNT(*)
                FROM organization_memberships om2
                WHERE om2.user_id = u.id AND om2.role IN ('ADMIN', 'GM')
              ) = 1
            """
        )
    )


def downgrade() -> None:
    op.drop_table("gm_credit_redemptions")
    op.drop_table("gm_credit_ledger_entries")
    op.drop_table("gm_credit_stores")
    op.drop_column("organizations", "gm_credits_enabled")