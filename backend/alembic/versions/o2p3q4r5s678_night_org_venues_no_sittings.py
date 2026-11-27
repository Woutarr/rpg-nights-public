"""night_org_venues_no_sittings

Revision ID: o2p3q4r5s678
Revises: n1o2p3q4r567
Create Date: 2026-11-04 12:00:00.000000

Organisation-scoped venues, structured series recurrence, sessions on occurrences.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID


revision: str = "o2p3q4r5s678"
down_revision: Union[str, Sequence[str], None] = "n1o2p3q4r567"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(name: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return name in insp.get_table_names()


def upgrade() -> None:
    if _table_exists("locations"):
        op.rename_table("locations", "venues")
    elif not _table_exists("venues"):
        op.create_table(
            "venues",
            sa.Column("id", UUID(as_uuid=True), nullable=False),
            sa.Column("organization_id", UUID(as_uuid=True), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("address", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    if _table_exists("venues"):
        cols = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("venues")}
        if "city_id" in cols and "organization_id" not in cols:
            op.add_column(
                "venues",
                sa.Column("organization_id", UUID(as_uuid=True), nullable=True),
            )
            op.execute(
                """
                UPDATE venues SET organization_id = (
                    SELECT id FROM organizations ORDER BY created_at LIMIT 1
                )
                WHERE organization_id IS NULL
                """
            )
            op.alter_column("venues", "organization_id", nullable=False)
            op.execute(
                'ALTER TABLE venues DROP CONSTRAINT IF EXISTS locations_city_id_fkey'
            )
            op.drop_column("venues", "city_id")
            op.create_foreign_key(
                "venues_organization_id_fkey",
                "venues",
                "organizations",
                ["organization_id"],
                ["id"],
                ondelete="CASCADE",
            )

        if "organization_id" in cols or "city_id" in cols:
            pass
        elif "organization_id" not in sa.inspect(op.get_bind()).get_columns("venues"):
            op.add_column(
                "venues",
                sa.Column("organization_id", UUID(as_uuid=True), nullable=False),
            )

    if _table_exists("cities"):
        op.drop_table("cities")

    room_cols = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("rooms")}
    if "location_id" in room_cols and "venue_id" not in room_cols:
        op.alter_column("rooms", "location_id", new_column_name="venue_id")

    if _table_exists("night_series"):
        ns_cols = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("night_series")}
        if "recurrence" in ns_cols:
            op.add_column(
                "night_series",
                sa.Column("organization_id", UUID(as_uuid=True), nullable=True),
            )
            op.add_column(
                "night_series",
                sa.Column("frequency", sa.String(length=20), nullable=True),
            )
            op.add_column("night_series", sa.Column("weekday", sa.Integer(), nullable=True))
            op.add_column(
                "night_series", sa.Column("day_of_month", sa.Integer(), nullable=True)
            )
            op.execute(
                """
                UPDATE night_series SET
                    organization_id = COALESCE(
                        organization_id,
                        (SELECT id FROM organizations ORDER BY created_at LIMIT 1)
                    ),
                    frequency = CASE
                        WHEN recurrence->>'type' = 'monthly_day' THEN 'MONTHLY'
                        ELSE 'WEEKLY'
                    END,
                    weekday = CASE
                        WHEN recurrence->>'type' = 'weekly'
                        THEN (recurrence->'weekdays'->>0)::int
                        ELSE NULL
                    END,
                    day_of_month = CASE
                        WHEN recurrence->>'type' = 'monthly_day'
                        THEN (recurrence->>'day')::int
                        ELSE NULL
                    END
                """
            )
            op.alter_column("night_series", "organization_id", nullable=False)
            op.alter_column("night_series", "frequency", nullable=False)
            op.create_foreign_key(
                "fk_night_series_organization_id",
                "night_series",
                "organizations",
                ["organization_id"],
                ["id"],
                ondelete="CASCADE",
            )
            if "default_location_id" in ns_cols:
                op.drop_constraint(
                    "night_series_default_location_id_fkey",
                    "night_series",
                    type_="foreignkey",
                )
                op.drop_column("night_series", "default_location_id")
            op.drop_column("night_series", "recurrence")
            if "sittings_template" in ns_cols:
                op.drop_column("night_series", "sittings_template")

    nt_cols = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("night_tables")}
    if "night_sitting_id" in nt_cols and "occurrence_id" not in nt_cols:
        op.add_column(
            "night_tables",
            sa.Column("occurrence_id", UUID(as_uuid=True), nullable=True),
        )
        op.execute(
            """
            UPDATE night_tables nt SET occurrence_id = ns.occurrence_id
            FROM night_sittings ns
            WHERE nt.night_sitting_id = ns.id
            """
        )
        op.alter_column("night_tables", "occurrence_id", nullable=False)
        op.drop_index(
            "ix_night_tables_active_sitting_room_table",
            table_name="night_tables",
            if_exists=True,
        )
        op.drop_constraint(
            "night_tables_night_sitting_id_fkey",
            "night_tables",
            type_="foreignkey",
        )
        op.drop_column("night_tables", "night_sitting_id")
        op.create_foreign_key(
            "night_tables_occurrence_id_fkey",
            "night_tables",
            "night_occurrences",
            ["occurrence_id"],
            ["id"],
            ondelete="CASCADE",
        )
        op.create_index(
            "ix_night_tables_active_occurrence_room_table",
            "night_tables",
            ["occurrence_id", "room_table_id"],
            unique=True,
            postgresql_where=sa.text("status = 'SUGGESTED'"),
        )

    if _table_exists("night_sittings"):
        op.drop_table("night_sittings")


def downgrade() -> None:
    raise NotImplementedError("Downgrade not supported for night org migration")
