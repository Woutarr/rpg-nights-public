"""Drop users.marketing_emails."""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "e0f1a2b345"
down_revision: Union[str, Sequence[str], None] = "d9e0f1a234"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("users", "marketing_emails")


def downgrade() -> None:
    import sqlalchemy as sa

    op.add_column(
        "users",
        sa.Column(
            "marketing_emails",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )