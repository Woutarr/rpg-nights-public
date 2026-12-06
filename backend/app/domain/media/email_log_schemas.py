"""Email log API schemas."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class EmailLogRead(BaseModel):
    id: UUID
    to_email: str
    to_name: Optional[str] = None
    subject: str
    status: str
    backend: str
    error_message: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedEmailLogsResponse(BaseModel):
    items: list[EmailLogRead]
    total: int