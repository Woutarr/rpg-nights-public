"""Audit log API schemas."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class AuditLogRead(BaseModel):
    id: UUID
    user_id: Optional[UUID] = None
    organization_id: Optional[UUID] = None
    action: str
    entity_type: str
    entity_id: UUID
    old_data: Optional[dict[str, Any]] = None
    new_data: Optional[dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedAuditLogsResponse(BaseModel):
    items: list[AuditLogRead]
    total: int