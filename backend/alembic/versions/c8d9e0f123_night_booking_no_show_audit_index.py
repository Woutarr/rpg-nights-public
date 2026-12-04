"""night_bookings.no_show and audit_logs org action index."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c8d9e0f123"
down_revision: Union[str, Sequence[str], None] = "b7c8d9e012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "night_bookings",
        sa.Column(
            "no_show",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column("night_bookings", "no_show", server_default=None)
    op.create_index(
        "ix_audit_logs_org_action_created",
        "audit_logs",
        ["organization_id", "action", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_org_action_created", table_name="audit_logs")
    op.drop_column("night_bookings", "no_show")