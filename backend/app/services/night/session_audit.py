"""Audit rows for session and booking lifecycle."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightBooking, NightOccurrence, NightTable
from app.domain.user.entity import User
from app.services.audit_service import AuditService

SESSION_EVENT_ACTIONS = frozenset(
    {
        "booking.confirmed",
        "booking.waitlisted",
        "booking.cancelled",
        "booking.removed",
        "booking.promoted",
        "booking.no_show",
        "table.status_changed",
    }
)

_BOOKING_ACTIONS = frozenset(
    a for a in SESSION_EVENT_ACTIONS if a.startswith("booking.")
)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.isoformat()


def _table_payload(
    table: NightTable,
    occurrence: Optional[NightOccurrence],
    *,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "table_title": table.title,
        "night_table_id": str(table.id),
        "occurrence_starts_at": _iso(occurrence.starts_at if occurrence else None),
    }
    if extra:
        data.update(extra)
    return data


async def record_table_status_audit(
    db: AsyncSession,
    *,
    organization_id: UUID,
    table: NightTable,
    occurrence: Optional[NightOccurrence],
    old_status: str,
    new_status: str,
    actor_id: Optional[UUID],
) -> None:
    audit = AuditService(db)
    payload = _table_payload(table, occurrence)
    await audit.record_org_action(
        actor_id=actor_id,
        organization_id=organization_id,
        action="table.status_changed",
        entity_type="night_table",
        entity_id=table.id,
        old_data={**payload, "status": old_status},
        new_data={**payload, "status": new_status},
    )


async def record_booking_audit(
    db: AsyncSession,
    *,
    organization_id: UUID,
    action: str,
    booking: NightBooking,
    table: NightTable,
    occurrence: Optional[NightOccurrence],
    player: User,
    actor_id: Optional[UUID],
    old_data: Optional[dict[str, Any]] = None,
    new_data: Optional[dict[str, Any]] = None,
) -> None:
    if action not in _BOOKING_ACTIONS:
        raise ValueError(f"Unknown booking audit action: {action}")
    base = _table_payload(
        table,
        occurrence,
        extra={
            "player_name": player.full_name or player.email,
            "player_user_id": str(player.id),
        },
    )
    audit = AuditService(db)
    await audit.record_org_action(
        actor_id=actor_id,
        organization_id=organization_id,
        action=action,
        entity_type="night_booking",
        entity_id=booking.id,
        old_data={**base, **(old_data or {})},
        new_data={**base, **(new_data or {})},
    )