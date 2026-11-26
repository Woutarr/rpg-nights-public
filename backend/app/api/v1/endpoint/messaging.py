"""Organisation messaging API (open-seat digest settings and preview)."""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import get_current_active_user
from app.api.deps.permissions import assert_same_organization
from app.core.database import get_db
from app.domain.messaging.schemas import (
    DigestPreviewRead,
    DiscordIntegrationRead,
    DiscordIntegrationUpdate,
    DiscordTestResult,
    MessageRunRead,
    MessagingSettingsRead,
    MessagingSettingsUpdate,
)
from app.domain.user.entity import User
from app.services.messaging.discord_integration_service import DiscordIntegrationService
from app.services.messaging.messaging_service import MessagingService

router = APIRouter()


@router.get("/{organization_id}/messaging/settings", response_model=MessagingSettingsRead)
async def get_messaging_settings(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).get_settings(organization_id)


@router.put("/{organization_id}/messaging/settings", response_model=MessagingSettingsRead)
async def update_messaging_settings(
    organization_id: UUID,
    payload: MessagingSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).update_settings(
        organization_id, payload, current_user
    )


@router.get(
    "/{organization_id}/messaging/open-seat-digest/preview",
    response_model=DigestPreviewRead,
)
async def preview_open_seat_digest(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).preview_digest(organization_id)


@router.get(
    "/{organization_id}/messaging/runs",
    response_model=List[MessageRunRead],
)
async def list_messaging_runs(
    organization_id: UUID,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).list_runs(organization_id, limit=limit)


@router.get(
    "/{organization_id}/messaging/integrations/discord",
    response_model=DiscordIntegrationRead,
)
async def get_discord_integration(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await DiscordIntegrationService(db).get_discord(organization_id)


@router.put(
    "/{organization_id}/messaging/integrations/discord",
    response_model=DiscordIntegrationRead,
)
async def update_discord_integration(
    organization_id: UUID,
    payload: DiscordIntegrationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await DiscordIntegrationService(db).update_discord(
        organization_id, payload, current_user
    )


@router.delete(
    "/{organization_id}/messaging/integrations/discord/webhook",
    response_model=DiscordIntegrationRead,
)
async def delete_discord_webhook(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await DiscordIntegrationService(db).clear_webhook(
        organization_id, current_user
    )


@router.post(
    "/{organization_id}/messaging/integrations/discord/test",
    response_model=DiscordTestResult,
)
async def test_discord_integration(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    messaging = MessagingService(db)
    return await DiscordIntegrationService(db).send_test(organization_id, messaging)