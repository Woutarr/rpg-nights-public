"""
GM credits API: org admin and host self-service.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.api.deps.permissions import assert_same_organization
from app.api.v1.endpoint.admin import require_admin
from app.core.database import get_db
from app.domain.gm_credit.schemas import (
    GmCreditAdminOverviewRead,
    GmCreditMyOverviewRead,
    PaginatedGmCreditAdminTransactionsResponse,
    GmCreditRedemptionCreate,
    GmCreditRedemptionRead,
    GmCreditRedemptionUpdate,
    GmCreditStoreCreate,
    GmCreditStoreRead,
    GmCreditStoreUpdate,
    OrganizationGmCreditsEnabledUpdate,
    OrganizationGmCreditPerSessionUpdate,
)
from app.domain.user.entity import User
from app.services.gm_credit_export import gm_credit_transactions_csv_bytes
from app.services.gm_credit_service import GmCreditService
from app.services.audit_service import AuditService

router = APIRouter()


@router.patch(
    "/{organization_id}/gm-credits-enabled",
    response_model=GmCreditAdminOverviewRead,
)
async def set_gm_credits_enabled(
    organization_id: UUID,
    body: OrganizationGmCreditsEnabledUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    from sqlalchemy import select
    from app.domain.organization.entity import Organization

    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    org = result.scalar_one_or_none()
    if org is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Organization not found")
    old_enabled = org.gm_credits_enabled
    org.gm_credits_enabled = body.gm_credits_enabled
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization",
        entity_id=organization_id,
        old_data={"gm_credits_enabled": old_enabled},
        new_data={"gm_credits_enabled": body.gm_credits_enabled},
    )
    await db.commit()
    svc = GmCreditService(db)
    return await svc.admin_overview(organization_id)


@router.patch(
    "/{organization_id}/gm-credit-per-session",
    response_model=GmCreditAdminOverviewRead,
)
async def set_gm_credit_per_session(
    organization_id: UUID,
    body: OrganizationGmCreditPerSessionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    from sqlalchemy import select
    from app.domain.organization.entity import Organization

    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    org = result.scalar_one_or_none()
    if org is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Organization not found")
    old = org.gm_credit_per_session
    org.gm_credit_per_session = body.gm_credit_per_session
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization",
        entity_id=organization_id,
        old_data={"gm_credit_per_session": old},
        new_data={"gm_credit_per_session": body.gm_credit_per_session},
    )
    await db.commit()
    svc = GmCreditService(db)
    return await svc.admin_overview(organization_id)


@router.get(
    "/{organization_id}/gm-credits",
    response_model=GmCreditAdminOverviewRead,
)
async def get_gm_credits_admin_overview(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    svc = GmCreditService(db)
    return await svc.admin_overview(organization_id)


@router.get(
    "/{organization_id}/gm-credits/pending-count",
    response_model=dict,
)
async def get_gm_credits_pending_count(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    count = await GmCreditService(db).pending_requested_count(organization_id)
    return {"pending_requested_count": count}


@router.get(
    "/{organization_id}/gm-credits/transactions",
    response_model=PaginatedGmCreditAdminTransactionsResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_gm_credits_admin_transactions(
    organization_id: UUID,
    q: Optional[str] = Query(None),
    amount: Optional[int] = Query(None, ge=0),
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sort: str = Query("-created_at"),
    skip: int = 0,
    limit: int = Query(50, le=500),
    format: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else limit
    items, total = await GmCreditService(db).list_admin_transactions(
        organization_id,
        q=q,
        amount=amount,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        skip=effective_skip,
        limit=effective_limit,
    )
    if csv_export:
        body = gm_credit_transactions_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="gm-credit-transactions.csv"',
            },
        )
    return PaginatedGmCreditAdminTransactionsResponse(items=items, total=total)


@router.get(
    "/{organization_id}/gm-credit-stores",
    response_model=list[GmCreditStoreRead],
)
async def list_gm_credit_stores(
    organization_id: UUID,
    include_archived: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    stores = await GmCreditService(db).list_stores(
        organization_id, include_archived=include_archived
    )
    return [GmCreditStoreRead.model_validate(s) for s in stores]


@router.post(
    "/{organization_id}/gm-credit-stores",
    response_model=GmCreditStoreRead,
)
async def create_gm_credit_store(
    organization_id: UUID,
    body: GmCreditStoreCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    store = await GmCreditService(db).create_store(
        organization_id, body.name, body.url
    )
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="CREATE",
        entity_type="gm_credit_store",
        entity_id=store.id,
        new_data={"name": store.name},
    )
    await db.commit()
    return GmCreditStoreRead.model_validate(store)


@router.patch(
    "/{organization_id}/gm-credit-stores/{store_id}",
    response_model=GmCreditStoreRead,
)
async def update_gm_credit_store(
    organization_id: UUID,
    store_id: UUID,
    body: GmCreditStoreUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    data = body.model_dump(exclude_unset=True)
    store = await GmCreditService(db).update_store(
        organization_id,
        store_id,
        data.get("name"),
        data.get("url"),
    )
    return GmCreditStoreRead.model_validate(store)


@router.post(
    "/{organization_id}/gm-credit-stores/{store_id}/archive",
    response_model=GmCreditStoreRead,
)
async def archive_gm_credit_store(
    organization_id: UUID,
    store_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    store = await GmCreditService(db).archive_store(organization_id, store_id)
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="gm_credit_store",
        entity_id=store_id,
        new_data={"archived": True},
    )
    await db.commit()
    return GmCreditStoreRead.model_validate(store)


@router.post(
    "/{organization_id}/gm-credit-redemptions/{redemption_id}/accept",
    response_model=GmCreditRedemptionRead,
)
async def accept_gm_credit_redemption(
    organization_id: UUID,
    redemption_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    row = await GmCreditService(db).accept_redemption(
        organization_id, redemption_id, current_user
    )
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="gm_credit_redemption",
        entity_id=redemption_id,
        new_data={"status": "ACCEPTED"},
    )
    await db.commit()
    return row


@router.post(
    "/{organization_id}/gm-credit-redemptions/{redemption_id}/reject",
    response_model=GmCreditRedemptionRead,
)
async def reject_gm_credit_redemption(
    organization_id: UUID,
    redemption_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    row = await GmCreditService(db).reject_redemption(
        organization_id, redemption_id, current_user
    )
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="gm_credit_redemption",
        entity_id=redemption_id,
        new_data={"status": "REJECTED"},
    )
    await db.commit()
    return row


@router.post(
    "/{organization_id}/gm-credit-redemptions/{redemption_id}/complete",
    response_model=GmCreditRedemptionRead,
)
async def complete_gm_credit_redemption(
    organization_id: UUID,
    redemption_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    await assert_same_organization(current_user, organization_id, db)
    row = await GmCreditService(db).complete_redemption(
        organization_id, redemption_id, current_user
    )
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="gm_credit_redemption",
        entity_id=redemption_id,
        new_data={"status": "COMPLETED"},
    )
    await db.commit()
    return row