"""GM credit DTOs."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.gm_credit.entity import GmCreditRedemptionStatus


class GmCreditStoreCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    url: Optional[str] = Field(None, max_length=2048)


class GmCreditStoreUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    url: Optional[str] = Field(None, max_length=2048)


class GmCreditStoreRead(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    url: Optional[str] = None
    archived_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationGmCreditsEnabledUpdate(BaseModel):
    gm_credits_enabled: bool


class OrganizationGmCreditPerSessionUpdate(BaseModel):
    gm_credit_per_session: int = Field(..., ge=0, le=100)


class GmCreditRedemptionCreate(BaseModel):
    store_id: UUID
    amount: int = Field(..., ge=1)


class GmCreditRedemptionUpdate(BaseModel):
    store_id: Optional[UUID] = None
    amount: Optional[int] = Field(None, ge=1)


class GmCreditRedemptionRead(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    store_id: UUID
    store_name: str
    store_url: Optional[str] = None
    amount: int
    status: str
    created_at: datetime
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    rejected_at: Optional[datetime] = None


class GmCreditLedgerEntryRead(BaseModel):
    id: UUID
    entry_type: str
    amount: int
    created_at: datetime
    night_table_id: Optional[UUID] = None
    night_table_title: Optional[str] = None
    occurrence_starts_at: Optional[datetime] = None


class GmCreditBalanceRead(BaseModel):
    organization_id: UUID
    available: int
    reserved: int
    earned_total: int
    completed_total: int


class GmCreditMyOverviewRead(BaseModel):
    organization_id: UUID
    gm_credits_enabled: bool
    balance: GmCreditBalanceRead
    stores: list[GmCreditStoreRead]
    ledger: list[GmCreditLedgerEntryRead]
    redemptions: list[GmCreditRedemptionRead]
    active_request: Optional[GmCreditRedemptionRead] = None


class GmCreditHostSummaryRead(BaseModel):
    user_id: UUID
    full_name: Optional[str] = None
    email: str
    available: int
    reserved: int
    pending_requested_count: int
    open_request: Optional[GmCreditRedemptionRead] = None


class GmCreditAdminOverviewRead(BaseModel):
    organization_id: UUID
    gm_credits_enabled: bool
    gm_credit_per_session: int = 1
    pending_requested_count: int
    stores: list[GmCreditStoreRead]
    hosts: list[GmCreditHostSummaryRead]
    redemptions: list[GmCreditRedemptionRead]


class GmCreditAdminTransactionRead(BaseModel):
    id: UUID
    kind: str
    amount: int
    created_at: datetime
    user_name: str
    user_email: str
    detail: Optional[str] = None
    status: Optional[str] = None


class PaginatedGmCreditAdminTransactionsResponse(BaseModel):
    items: list[GmCreditAdminTransactionRead]
    total: int