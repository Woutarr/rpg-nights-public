"""Organisation messaging API (open-seat digest settings and preview)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import get_current_active_user
from app.api.deps.permissions import assert_same_organization
from app.core.database import get_db
from app.domain.messaging.enums import MessageChannel, MessageType, RunOutcome
from app.domain.messaging.schemas import (
    DigestPreviewRead,
    DiscordIntegrationRead,
    DiscordIntegrationUpdate,
    DiscordTestRequest,
    DiscordTestResult,
    DiscordWebhookCreate,
    DiscordWebhookRead,
    TelegramChatCreate,
    TelegramChatRead,
    TelegramIntegrationRead,
    TelegramIntegrationUpdate,
    TelegramTestRequest,
    TelegramTestResult,
    MessageRunPage,
    MessageRunRead,
    MessageScheduleRead,
    MessageScheduleUpdate,
    WhatsAppGroupList,
    WhatsAppGroupSelect,
    WhatsAppIntegrationRead,
    WhatsAppIntegrationUpdate,
    WhatsAppLinkStart,
    WhatsAppLinkStatus,
    WhatsAppTestResult,
)
from app.domain.user.entity import User
from app.services.messaging.discord_integration_service import DiscordIntegrationService
from app.services.messaging.discord_webhook_service import DiscordWebhookService
from app.services.messaging.messaging_service import MessagingService
from app.services.messaging.telegram_chat_service import TelegramChatService
from app.services.messaging.telegram_integration_service import TelegramIntegrationService
from app.services.messaging.whatsapp_integration_service import WhatsAppIntegrationService

router = APIRouter()


@router.get(
    "/{organization_id}/messaging/messages",
    response_model=List[MessageScheduleRead],
)
async def list_message_schedules(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).list_messages(organization_id)


@router.get(
    "/{organization_id}/messaging/messages/{message_type}",
    response_model=MessageScheduleRead,
)
async def get_message_schedule(
    organization_id: UUID,
    message_type: MessageType,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).get_message(organization_id, message_type)


@router.patch(
    "/{organization_id}/messaging/messages/{message_type}",
    response_model=MessageScheduleRead,
)
async def update_message_schedule(
    organization_id: UUID,
    message_type: MessageType,
    payload: MessageScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).update_message(
        organization_id, message_type, payload, current_user
    )


@router.get(
    "/{organization_id}/messaging/messages/{message_type}/preview",
    response_model=DigestPreviewRead,
)
async def preview_message(
    organization_id: UUID,
    message_type: MessageType,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).preview_message(organization_id, message_type)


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
    return await MessagingService(db).preview_message(
        organization_id, MessageType.OPEN_SEAT_DIGEST
    )


@router.get(
    "/{organization_id}/messaging/messages/{message_type}/runs",
    response_model=List[MessageRunRead],
)
async def list_message_runs(
    organization_id: UUID,
    message_type: MessageType,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).list_runs(
        organization_id, message_type=message_type, limit=limit
    )


@router.get(
    "/{organization_id}/messaging/runs",
    response_model=MessageRunPage,
)
async def list_messaging_runs(
    organization_id: UUID,
    channel: Optional[MessageChannel] = None,
    outcome: Optional[RunOutcome] = None,
    message_type: Optional[MessageType] = None,
    include_internal: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Messaging log: channel sends (scheduled and test), newest first."""
    await assert_same_organization(current_user, organization_id, db)
    return await MessagingService(db).list_run_page(
        organization_id,
        channel=channel.value if channel else None,
        outcome=outcome.value if outcome else None,
        message_type=message_type.value if message_type else None,
        include_internal=include_internal,
        limit=limit,
        offset=offset,
    )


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


@router.get(
    "/{organization_id}/messaging/discord/webhooks",
    response_model=List[DiscordWebhookRead],
)
async def list_discord_webhooks(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await DiscordWebhookService(db).list_webhooks(organization_id)


@router.post(
    "/{organization_id}/messaging/discord/webhooks",
    response_model=DiscordWebhookRead,
    status_code=201,
)
async def create_discord_webhook(
    organization_id: UUID,
    payload: DiscordWebhookCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await DiscordWebhookService(db).add_webhook(
        organization_id, payload, current_user
    )


@router.delete(
    "/{organization_id}/messaging/discord/webhooks/{webhook_id}",
    status_code=204,
)
async def delete_discord_webhook_entry(
    organization_id: UUID,
    webhook_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    await DiscordWebhookService(db).delete_webhook(
        organization_id, webhook_id, current_user
    )


@router.post(
    "/{organization_id}/messaging/integrations/discord/test",
    response_model=DiscordTestResult,
)
async def test_discord_integration(
    organization_id: UUID,
    payload: DiscordTestRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    messaging = MessagingService(db)
    webhook_id = payload.webhook_id if payload else None
    return await DiscordIntegrationService(db).send_test(
        organization_id, messaging, webhook_id=webhook_id
    )


@router.get(
    "/{organization_id}/messaging/integrations/telegram",
    response_model=TelegramIntegrationRead,
)
async def get_telegram_integration(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await TelegramIntegrationService(db).get_telegram(organization_id)


@router.put(
    "/{organization_id}/messaging/integrations/telegram",
    response_model=TelegramIntegrationRead,
)
async def update_telegram_integration(
    organization_id: UUID,
    payload: TelegramIntegrationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await TelegramIntegrationService(db).update_telegram(
        organization_id, payload, current_user
    )


@router.get(
    "/{organization_id}/messaging/telegram/chats",
    response_model=List[TelegramChatRead],
)
async def list_telegram_chats(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await TelegramChatService(db).list_chats(organization_id)


@router.post(
    "/{organization_id}/messaging/telegram/chats",
    response_model=TelegramChatRead,
    status_code=201,
)
async def create_telegram_chat(
    organization_id: UUID,
    payload: TelegramChatCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await TelegramChatService(db).add_chat(
        organization_id, payload, current_user
    )


@router.delete(
    "/{organization_id}/messaging/telegram/chats/{chat_id}",
    status_code=204,
)
async def delete_telegram_chat_entry(
    organization_id: UUID,
    chat_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    await TelegramChatService(db).delete_chat(organization_id, chat_id, current_user)


@router.post(
    "/{organization_id}/messaging/integrations/telegram/test",
    response_model=TelegramTestResult,
)
async def test_telegram_integration(
    organization_id: UUID,
    payload: TelegramTestRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    messaging = MessagingService(db)
    chat_row_id = payload.chat_id if payload else None
    return await TelegramIntegrationService(db).send_test(
        organization_id, messaging, chat_row_id=chat_row_id
    )


@router.get(
    "/{organization_id}/messaging/integrations/whatsapp",
    response_model=WhatsAppIntegrationRead,
)
async def get_whatsapp_integration(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).get_whatsapp(
        organization_id, viewer=current_user
    )


@router.put(
    "/{organization_id}/messaging/integrations/whatsapp",
    response_model=WhatsAppIntegrationRead,
)
async def update_whatsapp_integration(
    organization_id: UUID,
    payload: WhatsAppIntegrationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).update_whatsapp(
        organization_id, payload, current_user
    )


@router.post(
    "/{organization_id}/messaging/integrations/whatsapp/disclosure",
    response_model=WhatsAppIntegrationRead,
)
async def acknowledge_whatsapp_disclosure(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).acknowledge_disclosure(
        organization_id, current_user
    )


@router.post(
    "/{organization_id}/messaging/integrations/whatsapp/link",
    response_model=WhatsAppLinkStatus,
)
async def start_whatsapp_link(
    organization_id: UUID,
    payload: WhatsAppLinkStart,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).start_link(
        organization_id, payload, current_user
    )


@router.get(
    "/{organization_id}/messaging/integrations/whatsapp/link",
    response_model=WhatsAppLinkStatus,
)
async def get_whatsapp_link_status(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).link_status(organization_id)


@router.get(
    "/{organization_id}/messaging/integrations/whatsapp/groups",
    response_model=WhatsAppGroupList,
)
async def list_whatsapp_groups(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).list_groups(organization_id)


@router.put(
    "/{organization_id}/messaging/integrations/whatsapp/group",
    response_model=WhatsAppIntegrationRead,
)
async def select_whatsapp_group(
    organization_id: UUID,
    payload: WhatsAppGroupSelect,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).select_group(
        organization_id,
        group_jid=payload.group_jid,
        group_name=payload.group_name,
        community_jid=payload.community_jid,
        user=current_user,
    )


@router.post(
    "/{organization_id}/messaging/integrations/whatsapp/test",
    response_model=WhatsAppTestResult,
)
async def test_whatsapp_integration(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    messaging = MessagingService(db)
    return await WhatsAppIntegrationService(db).send_test(organization_id, messaging)


@router.delete(
    "/{organization_id}/messaging/integrations/whatsapp",
    response_model=WhatsAppIntegrationRead,
)
async def unlink_whatsapp_integration(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await assert_same_organization(current_user, organization_id, db)
    return await WhatsAppIntegrationService(db).unlink(organization_id, current_user)