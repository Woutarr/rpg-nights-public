"""Map audit rows to session event log entries."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from app.domain.media.entity import AuditLog
from app.domain.night.session_event_schemas import SessionEventEntryRead
from app.domain.user.entity import User


def _pick(data: Optional[dict[str, Any]], key: str) -> Optional[str]:
    if not data:
        return None
    value = data.get(key)
    if value is None:
        return None
    return str(value)


def _pick_dt(data: Optional[dict[str, Any]], key: str) -> Optional[datetime]:
    raw = _pick(data, key)
    if not raw:
        return None
    return datetime.fromisoformat(raw)


def session_event_from_audit(
    log: AuditLog, actor: Optional[User]
) -> SessionEventEntryRead:
    new_data = log.new_data or {}
    old_data = log.old_data or {}
    actor_name = "System"
    if actor is not None:
        actor_name = actor.full_name or actor.email
    player_name = _pick(new_data, "player_name") or _pick(old_data, "player_name")
    table_title = _pick(new_data, "table_title") or _pick(old_data, "table_title")
    occurrence_starts_at = _pick_dt(new_data, "occurrence_starts_at") or _pick_dt(
        old_data, "occurrence_starts_at"
    )
    status_before = _pick(old_data, "status")
    status_after = _pick(new_data, "status")
    cancel_cause = _pick(new_data, "cancel_cause") or _pick(old_data, "cancel_cause")
    return SessionEventEntryRead(
        id=log.id,
        created_at=log.created_at,
        action=log.action,
        entity_type=log.entity_type,
        entity_id=log.entity_id,
        actor_name=actor_name,
        actor_user_id=log.user_id,
        player_name=player_name,
        table_title=table_title,
        occurrence_starts_at=occurrence_starts_at,
        status_before=status_before,
        status_after=status_after,
        cancel_cause=cancel_cause,
        old_data=old_data or None,
        new_data=new_data or None,
    )