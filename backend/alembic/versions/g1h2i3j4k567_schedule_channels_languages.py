"""Per-message channels and languages; drop org-level digest language flags."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "g1h2i3j4k567"
down_revision: Union[str, None] = "f0a1b2c3d456"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "org_message_schedules",
        sa.Column("channels", JSONB, nullable=False, server_default="[]"),
    )
    op.add_column(
        "org_message_schedules",
        sa.Column("languages", JSONB, nullable=False, server_default="[]"),
    )

    conn = op.get_bind()
    conn.execute(
        sa.text(
            """
            UPDATE org_message_schedules s
            SET languages = (
                SELECT COALESCE(
                    jsonb_agg(lang ORDER BY lang),
                    '[]'::jsonb
                )
                FROM (
                    SELECT 'en' AS lang
                    FROM organizations o
                    WHERE o.id = s.organization_id AND o.message_lang_en
                    UNION ALL
                    SELECT 'nl' AS lang
                    FROM organizations o
                    WHERE o.id = s.organization_id AND o.message_lang_nl
                ) langs
            )
            """
        )
    )
    conn.execute(
        sa.text(
            """
            UPDATE org_message_schedules s
            SET channels = COALESCE(
                (
                    SELECT jsonb_agg(DISTINCT i.channel ORDER BY i.channel)
                    FROM org_channel_integrations i
                    WHERE i.organization_id = s.organization_id AND i.enabled = true
                ),
                '[]'::jsonb
            )
            """
        )
    )
    conn.execute(
        sa.text(
            """
            UPDATE org_message_schedules
            SET channels = '["DISCORD","WHATSAPP"]'::jsonb
            WHERE channels = '[]'::jsonb OR channels IS NULL
            """
        )
    )
    conn.execute(
        sa.text(
            """
            UPDATE org_message_schedules
            SET languages = '["en"]'::jsonb
            WHERE languages = '[]'::jsonb OR languages IS NULL
            """
        )
    )

    op.drop_column("organizations", "message_lang_en")
    op.drop_column("organizations", "message_lang_nl")


def downgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("message_lang_en", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.add_column(
        "organizations",
        sa.Column("message_lang_nl", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.drop_column("org_message_schedules", "languages")
    op.drop_column("org_message_schedules", "channels")