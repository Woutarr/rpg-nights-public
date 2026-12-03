"""Central audit log writes with org scoping and redaction."""
from __future__ import annotations

import copy
import re
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import String, cast, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import AuditLog
from app.domain.user.entity import User

_SENSITIVE_KEY_RE = re.compile(
    r"(password|secret|token|webhook|api_key|credential)",
    re.IGNORECASE,
)


def _redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        return sanitize_audit_data(value)
    if isinstance(value, list):
        return [_redact_value(v) for v in value]
    return "[redacted]"


def sanitize_audit_data(data: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not data:
        return data
    out: dict[str, Any] = {}
    for key, value in data.items():
        if _SENSITIVE_KEY_RE.search(key):
            out[key] = "[redacted]"
        elif isinstance(value, dict):
            out[key] = sanitize_audit_data(value)
        elif isinstance(value, list):
            out[key] = [_redact_value(v) for v in value]
        else:
            out[key] = copy.deepcopy(value)
    return out


class AuditService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def record_org_action(
        self,
        *,
        actor_id: Optional[UUID],
        organization_id: UUID,
        action: str,
        entity_type: str,
        entity_id: UUID,
        old_data: Optional[dict[str, Any]] = None,
        new_data: Optional[dict[str, Any]] = None,
    ) -> None:
        self.db.add(
            AuditLog(
                user_id=actor_id,
                organization_id=organization_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                old_data=sanitize_audit_data(old_data),
                new_data=sanitize_audit_data(new_data),
            )
        )

    async def record_platform_action(
        self,
        *,
        actor_id: UUID,
        action: str,
        entity_type: str,
        entity_id: UUID,
        old_data: Optional[dict[str, Any]] = None,
        new_data: Optional[dict[str, Any]] = None,
    ) -> None:
        self.db.add(
            AuditLog(
                user_id=actor_id,
                organization_id=None,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                old_data=sanitize_audit_data(old_data),
                new_data=sanitize_audit_data(new_data),
            )
        )

    def _audit_order(self, sort: str):
        descending = sort.startswith("-")
        key = sort[1:] if descending else sort
        col = AuditLog.created_at
        if key == "action":
            col = AuditLog.action
        elif key == "entity_type":
            col = AuditLog.entity_type
        return col.desc() if descending else col.asc()

    def _audit_filters(
        self,
        *,
        organization_id: Optional[UUID] = None,
        platform_only: bool = False,
        q: Optional[str] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list:
        filters: list = []
        if platform_only:
            filters.append(AuditLog.organization_id.is_(None))
        elif organization_id is not None:
            filters.append(AuditLog.organization_id == organization_id)
        if action:
            filters.append(AuditLog.action == action)
        if entity_type:
            filters.append(AuditLog.entity_type == entity_type)
        if date_from is not None:
            filters.append(AuditLog.created_at >= date_from)
        if date_to is not None:
            filters.append(AuditLog.created_at <= date_to)
        if q and q.strip():
            pattern = f"%{q.strip()}%"
            filters.append(
                or_(
                    AuditLog.action.ilike(pattern),
                    AuditLog.entity_type.ilike(pattern),
                    cast(AuditLog.entity_id, String).ilike(pattern),
                )
            )
        return filters

    async def list_for_organization(
        self,
        organization_id: UUID,
        *,
        q: Optional[str] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort: str = "-created_at",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[AuditLog], int]:
        filters = self._audit_filters(
            organization_id=organization_id,
            q=q,
            action=action,
            entity_type=entity_type,
            date_from=date_from,
            date_to=date_to,
        )
        total = int(
            (
                await self.db.execute(
                    select(func.count()).select_from(AuditLog).where(*filters)
                )
            ).scalar_one()
        )
        result = await self.db.execute(
            select(AuditLog)
            .where(*filters)
            .order_by(self._audit_order(sort))
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all()), total

    async def list_platform(
        self,
        *,
        q: Optional[str] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort: str = "-created_at",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[AuditLog], int]:
        filters = self._audit_filters(
            platform_only=True,
            q=q,
            action=action,
            entity_type=entity_type,
            date_from=date_from,
            date_to=date_to,
        )
        total = int(
            (
                await self.db.execute(
                    select(func.count()).select_from(AuditLog).where(*filters)
                )
            ).scalar_one()
        )
        result = await self.db.execute(
            select(AuditLog)
            .where(*filters)
            .order_by(self._audit_order(sort))
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all()), total

    def _payment_log_order(self, sort: str):
        descending = sort.startswith("-")
        key = sort[1:] if descending else sort
        player_name = func.coalesce(
            AuditLog.new_data.op("->>")("player_name"),
            AuditLog.old_data.op("->>")("player_name"),
            "",
        )
        table_title = func.coalesce(
            AuditLog.new_data.op("->>")("table_title"),
            AuditLog.old_data.op("->>")("table_title"),
            "",
        )
        accepted_by = func.coalesce(User.full_name, User.email, "")
        if key == "player":
            col = player_name
        elif key == "table":
            col = table_title
        elif key == "accepted_by":
            col = accepted_by
        else:
            col = AuditLog.created_at
        return col.desc() if descending else col.asc()

    async def list_payment_log_for_organization(
        self,
        organization_id: UUID,
        *,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        search: Optional[str] = None,
        sort: str = "-created_at",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[tuple[AuditLog, User | None]], int]:
        filters = [
            AuditLog.organization_id == organization_id,
            AuditLog.action.in_(("PAYMENT", "booking.no_show")),
            AuditLog.entity_type == "night_booking",
        ]
        if date_from is not None:
            filters.append(AuditLog.created_at >= date_from)
        if date_to is not None:
            filters.append(AuditLog.created_at <= date_to)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            player_col = func.coalesce(
                AuditLog.new_data.op("->>")("player_name"),
                AuditLog.old_data.op("->>")("player_name"),
            )
            table_col = func.coalesce(
                AuditLog.new_data.op("->>")("table_title"),
                AuditLog.old_data.op("->>")("table_title"),
            )
            filters.append(
                or_(
                    player_col.ilike(pattern),
                    table_col.ilike(pattern),
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                )
            )
        base = (
            select(AuditLog, User)
            .outerjoin(User, User.id == AuditLog.user_id)
            .where(*filters)
        )
        total_result = await self.db.execute(
            select(func.count())
            .select_from(AuditLog)
            .outerjoin(User, User.id == AuditLog.user_id)
            .where(*filters)
        )
        total = int(total_result.scalar_one())
        stmt = (
            base.order_by(self._payment_log_order(sort))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.all()), total