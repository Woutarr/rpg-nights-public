"""Central audit log writes with org scoping and redaction."""
from __future__ import annotations

import copy
import re
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import desc, func, select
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
        actor_id: UUID,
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

    async def list_for_organization(
        self,
        organization_id: UUID,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[AuditLog], int]:
        base = select(AuditLog).where(AuditLog.organization_id == organization_id)
        total_result = await self.db.execute(
            select(AuditLog.id).where(AuditLog.organization_id == organization_id)
        )
        total = len(total_result.all())
        result = await self.db.execute(
            base.order_by(desc(AuditLog.created_at)).offset(skip).limit(limit)
        )
        return list(result.scalars().all()), total

    async def list_platform(
        self,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[AuditLog], int]:
        base = select(AuditLog).where(AuditLog.organization_id.is_(None))
        total_result = await self.db.execute(
            select(AuditLog.id).where(AuditLog.organization_id.is_(None))
        )
        total = len(total_result.all())
        result = await self.db.execute(
            base.order_by(desc(AuditLog.created_at)).offset(skip).limit(limit)
        )
        return list(result.scalars().all()), total

    async def list_payment_log_for_organization(
        self,
        organization_id: UUID,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[tuple[AuditLog, User | None]], int]:
        filters = (
            AuditLog.organization_id == organization_id,
            AuditLog.action == "PAYMENT",
            AuditLog.entity_type == "night_booking",
        )
        total_result = await self.db.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(*filters)
        )
        total = int(total_result.scalar_one())
        stmt = (
            select(AuditLog, User)
            .outerjoin(User, User.id == AuditLog.user_id)
            .where(*filters)
            .order_by(desc(AuditLog.created_at))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.all()), total