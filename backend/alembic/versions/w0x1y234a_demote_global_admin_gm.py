"""Demote global ADMIN and GM to USER

Revision ID: w0x1y234a
Revises: v9w0x1y234
Create Date: 2026-11-10 14:00:00.000000

Staff capabilities live in organization_memberships only.
"""
from typing import Sequence, Union

from alembic import op


revision: str = "w0x1y234a"
down_revision: Union[str, Sequence[str], None] = "v9w0x1y234"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO organization_memberships (id, user_id, organization_id, role, created_at)
        SELECT gen_random_uuid(), u.id, u.organization_id, 'ADMIN', now()
        FROM users u
        WHERE u.global_role = 'ADMIN'
          AND u.organization_id IS NOT NULL
          AND NOT EXISTS (
            SELECT 1 FROM organization_memberships om
            WHERE om.user_id = u.id AND om.organization_id = u.organization_id
          )
        """
    )
    op.execute(
        """
        UPDATE users SET global_role = 'USER'
        WHERE global_role IN ('ADMIN', 'GM')
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE users u SET global_role = 'ADMIN'
        WHERE EXISTS (
            SELECT 1 FROM organization_memberships om
            WHERE om.user_id = u.id AND om.role = 'ADMIN'
        )
        AND u.global_role = 'USER'
        AND u.global_role != 'SUPER_ADMIN'
        """
    )
