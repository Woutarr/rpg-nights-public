"""Remove exhibitions, partners, and related tables.

Revision ID: y2z3a4b567
Revises: x1y2z3a456
Create Date: 2026-03-21
"""
from typing import Sequence, Union

from alembic import op

revision: str = "y2z3a4b567"
down_revision: Union[str, Sequence[str], None] = "x1y2z3a456"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = [
    "notifications",
    "moderation_comments",
    "bookings",
    "game_sessions",
    "exhibition_registrations",
    "user_exhibition_roles",
    "safety_tools",
    "time_slots",
    "physical_tables",
    "zones",
    "event_requests",
    "exhibitions",
    "group_permissions",
    "user_group_memberships",
    "user_groups",
]


def upgrade() -> None:
    for table in _TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")


def downgrade() -> None:
    raise NotImplementedError("Downgrade not supported for exhibition removal migration")