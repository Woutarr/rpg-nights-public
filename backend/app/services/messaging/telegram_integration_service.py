"""Telegram integration configuration and test sends."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_secret, encrypt_secret
from app.domain.media.entity import AuditLog
from app.domain.messaging.enums import IntegrationStatus, MessageChannel, MessageType
from app.domain.messaging.schemas import (
    TelegramIntegrationRead,
    TelegramIntegrationUpdate,
    TelegramTestResult,
)
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.test_send_log import record_test_send
from app.infrastructure.telegram_client import TelegramBotClient, TelegramBotError
from app.services.messaging.telegram.dispatcher import TelegramDispatcher
from app.services.messaging.telegram.token import mask_bot_token, validate_bot_token


class TelegramIntegrationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)
        self._client = TelegramBotClient()

    async def get_telegram(self, organization_id: UUID) -> TelegramIntegrationRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.TELEGRAM
        )
        await self.db.commit()
        return await self._to_read(organization_id, integration)

    async def _to_read(
        self, organization_id: UUID, integration
    ) -> TelegramIntegrationRead:
        chat_count = await self.repo.count_telegram_chats(organization_id)
        masked_token = None
        if integration.secret_encrypted:
            try:
                plain = decrypt_secret(integration.secret_encrypted)
                masked_token = mask_bot_token(plain)
            except ValueError:
                masked_token = None
        configured_by_name = None
        if integration.configured_by_user:
            configured_by_name = integration.configured_by_user.full_name
        elif integration.configured_by_user_id and integration.configured_by_user is None:
            from sqlalchemy import select

            from app.domain.user.entity import User as UserModel

            result = await self.db.execute(
                select(UserModel).where(UserModel.id == integration.configured_by_user_id)
            )
            user = result.scalar_one_or_none()
            configured_by_name = user.full_name if user else None

        return TelegramIntegrationRead(
            enabled=integration.enabled,
            status=integration.status,
            has_bot_token=bool(integration.secret_encrypted),
            chat_count=chat_count,
            masked_bot_token=masked_token,
            last_success_at=integration.last_success_at,
            last_error=integration.last_error,
            last_error_at=integration.last_error_at,
            configured_by_user_id=integration.configured_by_user_id,
            configured_by_name=configured_by_name,
            configured_at=integration.configured_at,
        )

    async def _write_audit(
        self,
        user: User,
        organization_id: UUID,
        integration_id: UUID,
        old_data: dict,
        new_data: dict,
    ) -> None:
        from app.services.audit_service import sanitize_audit_data

        self.db.add(
            AuditLog(
                user_id=user.id,
                organization_id=organization_id,
                action="UPDATE",
                entity_type="org_channel_integration",
                entity_id=integration_id,
                old_data=sanitize_audit_data(old_data),
                new_data=sanitize_audit_data(new_data),
            )
        )

    async def update_telegram(
        self,
        organization_id: UUID,
        payload: TelegramIntegrationUpdate,
        user: User,
    ) -> TelegramIntegrationRead:
        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.TELEGRAM
        )
        old_audit = {
            "enabled": integration.enabled,
            "status": integration.status,
            "has_bot_token": bool(integration.secret_encrypted),
        }
        data = payload.model_dump(exclude_unset=True)
        if "bot_token" in data and data["bot_token"] is not None:
            token = data["bot_token"].strip()
            if not validate_bot_token(token):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid Telegram bot token",
                )
            try:
                await self._client.get_me(token)
            except TelegramBotError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(exc),
                ) from exc
            integration.secret_encrypted = encrypt_secret(token)
            integration.status = IntegrationStatus.CONNECTED.value
            integration.last_error = None
            integration.last_error_at = None

        if "enabled" in data:
            wants_enabled = bool(data["enabled"])
            chat_count = await self.repo.count_telegram_chats(organization_id)
            if wants_enabled and not integration.secret_encrypted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Save a Telegram bot token before enabling",
                )
            if wants_enabled and chat_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Add at least one Telegram chat before enabling",
                )
            integration.enabled = wants_enabled
            if not wants_enabled:
                integration.status = IntegrationStatus.NOT_CONNECTED.value

        new_audit = {
            "enabled": integration.enabled,
            "status": integration.status,
            "has_bot_token": bool(integration.secret_encrypted),
        }
        integration.configured_by_user_id = user.id
        integration.configured_at = datetime.now(tz=ZoneInfo("UTC"))
        await self._write_audit(user, organization_id, integration.id, old_audit, new_audit)
        await self.db.commit()
        await self.db.refresh(integration)
        return await self._to_read(organization_id, integration)

    async def send_test(
        self,
        organization_id: UUID,
        messaging_service,
        *,
        chat_row_id: UUID | None = None,
    ) -> TelegramTestResult:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        integration = await self.repo.get_integration(
            organization_id, MessageChannel.TELEGRAM
        )
        if not integration or not integration.enabled:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Telegram integration is not enabled",
            )
        if not integration.secret_encrypted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Telegram bot token not configured",
            )

        if chat_row_id is None:
            chats = await self.repo.list_telegram_chats(organization_id)
            if not chats:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Telegram chat not configured",
                )
            chat_row = chats[0]
        else:
            chat_row = await self.repo.get_telegram_chat(organization_id, chat_row_id)
            if not chat_row:
                raise HTTPException(status_code=404, detail="Chat not found")

        now_utc = datetime.now(tz=ZoneInfo("UTC"))
        local_date = now_utc.astimezone(ZoneInfo(org.timezone)).date().isoformat()
        prefix = f"[Test] {local_date}\n\n"

        message_type = MessageType.OPEN_SEAT_DIGEST
        digest, _org = await messaging_service.build_preview_digest(
            organization_id, message_type, now_utc=now_utc
        )
        schedule = await messaging_service.repo.ensure_schedule(
            organization_id, message_type
        )
        languages = list(schedule.languages or [])
        dispatcher = TelegramDispatcher(client=self._client)

        if digest.is_empty or not languages:
            body = f"Telegram is connected for {org.name}"
            content = f"{prefix}{body}"
        else:
            parts = dispatcher.render(digest, languages)
            body = "\n\n".join(parts)
            content = f"{prefix}{body}"
            if len(content) > 4096:
                content = content[:4093] + "..."

        try:
            token = decrypt_secret(integration.secret_encrypted)
            await self._client.send_message(token, chat_row.chat_id, content)
            integration.status = IntegrationStatus.CONNECTED.value
            integration.last_success_at = now_utc
            integration.last_error = None
            integration.last_error_at = None
            await record_test_send(
                self.repo,
                organization_id=organization_id,
                channel=MessageChannel.TELEGRAM,
                tz_name=org.timezone,
                content=content,
                error=None,
                now_utc=now_utc,
            )
            await self.db.commit()
            return TelegramTestResult(ok=True, error=None)
        except Exception as exc:
            integration.status = IntegrationStatus.ERROR.value
            integration.last_error = str(exc)
            integration.last_error_at = now_utc
            await record_test_send(
                self.repo,
                organization_id=organization_id,
                channel=MessageChannel.TELEGRAM,
                tz_name=org.timezone,
                content=content,
                error=str(exc),
                now_utc=now_utc,
            )
            await self.db.commit()
            return TelegramTestResult(ok=False, error=str(exc))