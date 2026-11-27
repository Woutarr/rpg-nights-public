"""Discord webhooks table and per-message destinations."""

from __future__ import annotations

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "l6m7n8o9p012"
down_revision: Union[str, None] = "k5l6m7n8p901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "org_discord_webhooks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(64), nullable=False),
        sa.Column("secret_encrypted", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("organization_id", "label", name="uq_org_discord_webhook_label"),
    )
    op.create_index(
        "ix_org_discord_webhooks_organization_id",
        "org_discord_webhooks",
        ["organization_id"],
    )

    op.add_column(
        "org_message_schedules",
        sa.Column("discord_webhook_id", UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "org_message_schedules",
        sa.Column("whatsapp_group_jid", sa.String(255), nullable=True),
    )
    op.add_column(
        "org_message_schedules",
        sa.Column("whatsapp_group_name", sa.String(255), nullable=True),
    )
    op.create_foreign_key(
        "fk_org_message_schedules_discord_webhook",
        "org_message_schedules",
        "org_discord_webhooks",
        ["discord_webhook_id"],
        ["id"],
        ondelete="SET NULL",
    )

    connection = op.get_bind()
    integrations = connection.execute(
        sa.text(
            """
            SELECT id, organization_id, secret_encrypted, config
            FROM org_channel_integrations
            WHERE channel = 'DISCORD' AND secret_encrypted IS NOT NULL
            """
        )
    ).fetchall()

    org_webhook_ids: dict[str, str] = {}
    for row in integrations:
        org_id = str(row.organization_id)
        if org_id in org_webhook_ids:
            continue
        webhook_id = uuid.uuid4()
        connection.execute(
            sa.text(
                """
                INSERT INTO org_discord_webhooks
                (id, organization_id, label, secret_encrypted, created_at)
                VALUES (:id, :org_id, 'Default', :secret, now())
                """
            ),
            {"id": webhook_id, "org_id": row.organization_id, "secret": row.secret_encrypted},
        )
        org_webhook_ids[org_id] = str(webhook_id)

    for org_id, wh_id in org_webhook_ids.items():
        connection.execute(
            sa.text(
                """
                UPDATE org_message_schedules
                SET discord_webhook_id = :wh_id
                WHERE organization_id = :org_id
                  AND channels::jsonb @> '["DISCORD"]'::jsonb
                """
            ),
            {"wh_id": wh_id, "org_id": org_id},
        )

    wa_rows = connection.execute(
        sa.text(
            """
            SELECT organization_id, config
            FROM org_channel_integrations
            WHERE channel = 'WHATSAPP' AND config IS NOT NULL
            """
        )
    ).fetchall()
    for row in wa_rows:
        cfg = row.config or {}
        if not isinstance(cfg, dict):
            continue
        jid = cfg.get("group_jid")
        if not jid:
            continue
        gname = cfg.get("group_name")
        connection.execute(
            sa.text(
                """
                UPDATE org_message_schedules
                SET whatsapp_group_jid = :jid,
                    whatsapp_group_name = :gname
                WHERE organization_id = :org_id
                  AND channels::jsonb @> '["WHATSAPP"]'::jsonb
                """
            ),
            {"jid": jid, "gname": gname, "org_id": row.organization_id},
        )

    connection.execute(
        sa.text(
            """
            UPDATE org_channel_integrations
            SET secret_encrypted = NULL
            WHERE channel = 'DISCORD'
            """
        )
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_org_message_schedules_discord_webhook",
        "org_message_schedules",
        type_="foreignkey",
    )
    op.drop_column("org_message_schedules", "whatsapp_group_name")
    op.drop_column("org_message_schedules", "whatsapp_group_jid")
    op.drop_column("org_message_schedules", "discord_webhook_id")
    op.drop_index("ix_org_discord_webhooks_organization_id", table_name="org_discord_webhooks")
    op.drop_table("org_discord_webhooks")