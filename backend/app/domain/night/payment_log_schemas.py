"""Payment log API schemas (org admin)."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class PaymentLogEntryRead(BaseModel):
    id: UUID
    created_at: datetime
    accepted_by_name: str
    accepted_by_email: str
    table_title: str
    player_name: str
    paid: bool
    no_show: bool = False
    booking_id: UUID


class PaginatedPaymentLogResponse(BaseModel):
    items: list[PaymentLogEntryRead]
    total: int