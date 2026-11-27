"""Super admin messaging overview and WhatsApp controls."""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.permissions import require_super_admin
from app.core.database import get_db
from app.domain.messaging.schemas import (
    MessagingOverviewRow,
    WhatsAppAdminTargetUpdate,
    WhatsAppIntegrationRead,
)
from app.domain.user.entity import User
from app.services.messaging.whatsapp_admin_service import WhatsAppAdminService

router = APIRouter()


@router.get("/overview", response_model=List[MessagingOverviewRow])
async def messaging_overview(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_super_admin),
):
    return await WhatsAppAdminService(db).overview()


@router.post("/orgs/{organization_id}/whatsapp/setup-request", status_code=204)
async def request_whatsapp_setup(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_super_admin),
):
    await WhatsAppAdminService(db).request_setup(organization_id, user)


@router.delete("/orgs/{organization_id}/whatsapp/setup-request", status_code=204)
async def cancel_whatsapp_setup(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_super_admin),
):
    await WhatsAppAdminService(db).cancel_setup_request(organization_id, user)


@router.post(
    "/orgs/{organization_id}/whatsapp/revoke",
    response_model=WhatsAppIntegrationRead,
)
async def revoke_whatsapp(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_super_admin),
):
    return await WhatsAppAdminService(db).revoke(organization_id, user)


@router.post(
    "/orgs/{organization_id}/whatsapp/opt-out",
    response_model=WhatsAppIntegrationRead,
)
async def override_whatsapp_opt_out(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_super_admin),
):
    return await WhatsAppAdminService(db).set_override_opt_out(organization_id, user)


@router.put(
    "/orgs/{organization_id}/whatsapp/target",
    response_model=WhatsAppIntegrationRead,
)
async def update_whatsapp_target(
    organization_id: UUID,
    payload: WhatsAppAdminTargetUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_super_admin),
):
    return await WhatsAppAdminService(db).update_target(organization_id, payload, user)