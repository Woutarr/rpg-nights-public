"""organization_memberships

Revision ID: v9w0x1y234
Revises: u8v9w0x123
Create Date: 2026-11-10 12:15:00.000000

Per-organisation user roles for club nights and org admin scope.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "v9w0x1y234"
down_revision: Union[str, Sequence[str], None] = "u8v9w0x123"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "organization_memberships",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "organization_id", name="uq_org_membership_user_org"
        ),
    )
    op.create_index(
        "ix_organization_memberships_org_id",
        "organization_memberships",
        ["organization_id"],
    )
    op.create_index(
        "ix_organization_memberships_user_id",
        "organization_memberships",
        ["user_id"],
    )
    op.execute(
        sa.text(
            "INSERT INTO organization_memberships (id, user_id, organization_id, role) "
            "SELECT gen_random_uuid(), u.id, u.organization_id, 'ADMIN' "
            "FROM users u "
            "WHERE u.global_role = 'ADMIN' AND u.organization_id IS NOT NULL"
        )
    )


def downgrade() -> None:
    op.drop_index("ix_organization_memberships_user_id", table_name="organization_memberships")
    op.drop_index("ix_organization_memberships_org_id", table_name="organization_memberships")
    op.drop_table("organization_memberships")
