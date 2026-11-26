"""Move timezone from users and night_series to organizations

Revision ID: b6c7d8e9f012
Revises: z4a5b6c789
Create Date: 2026-11-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b6c7d8e9f012"
down_revision: Union[str, Sequence[str], None] = "a2b3c4d5e6f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_TZ = "Europe/Amsterdam"


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default=DEFAULT_TZ,
        ),
    )

    conn = op.get_bind()
    conflicts = conn.execute(
        sa.text(
            """
            SELECT organization_id::text
            FROM night_series
            GROUP BY organization_id
            HAVING COUNT(DISTINCT timezone) > 1
            """
        )
    ).fetchall()
    if conflicts:
        org_ids = ", ".join(row[0] for row in conflicts)
        raise RuntimeError(
            f"Cannot migrate: organizations with mixed series timezones: {org_ids}"
        )

    conn.execute(
        sa.text(
            """
            UPDATE organizations o
            SET timezone = s.tz
            FROM (
                SELECT organization_id, MIN(timezone) AS tz
                FROM night_series
                GROUP BY organization_id
            ) s
            WHERE o.id = s.organization_id
            """
        )
    )

    op.drop_column("night_series", "timezone")
    op.drop_column("users", "timezone")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column("timezone", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "night_series",
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default=DEFAULT_TZ,
        ),
    )

    conn = op.get_bind()
    conn.execute(
        sa.text(
            """
            UPDATE night_series ns
            SET timezone = o.timezone
            FROM organizations o
            WHERE ns.organization_id = o.id
            """
        )
    )

    op.drop_column("organizations", "timezone")