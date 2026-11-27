"""Discord integration configuration and test sends."""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_secret, encrypt_secret
from app.domain.media.entity import AuditLog
from app.domain.messaging.enums import IntegrationStatus, MessageChannel
from app.domain.messaging.schemas import (
    DiscordIntegrationRead,
    DiscordIntegrationUpdate,
    DiscordTestResult,
)
from app.domain.user.entity import User
from app.infrastructure.discord_client import DiscordWebhookClient
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.digest_renderer import render_open_seat_digest
from app.services.messaging.discord.dispatcher import DiscordDispatcher
from app.services.messaging.discord.webhook import mask_webhook_url, validate_webhook_url


class DiscordIntegrationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)
        self._client = DiscordWebhookClient()

    async def get_discord(self, organization_id: UUID) -> DiscordIntegrationRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.DISCORD
        )
        await self.db.commit()
        return await self._to_read(integration)

    async def _to_read(self, integration) -> DiscordIntegrationRead:
        masked = None
        has_webhook = bool(integration.secret_encrypted)
        if has_webhook:
            try:
                plain = decrypt_secret(integration.secret_encrypted)
                masked = mask_webhook_url(plain)
            except ValueError:
                masked = None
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

        return DiscordIntegrationRead(
            enabled=integration.enabled,
            status=integration.status,
            has_webhook=has_webhook,
            masked_webhook=masked,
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
        integration_id: UUID,
        old_data: dict,
        new_data: dict,
    ) -> None:
        self.db.add(
            AuditLog(
                user_id=user.id,
                action="UPDATE",
                entity_type="org_channel_integration",
                entity_id=integration_id,
                old_data=old_data,
                new_data=new_data,
            )
        )

    async def update_discord(
        self,
        organization_id: UUID,
        payload: DiscordIntegrationUpdate,
        user: User,
    ) -> DiscordIntegrationRead:
        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.DISCORD
        )
        old_audit = {
            "enabled": integration.enabled,
            "has_webhook": bool(integration.secret_encrypted),
            "status": integration.status,
        }
        data = payload.model_dump(exclude_unset=True)
        if "webhook_url" in data:
            url = (data["webhook_url"] or "").strip()
            if url and not validate_webhook_url(url):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid Discord webhook URL",
                )
            if url:
                integration.secret_encrypted = encrypt_secret(url)
                integration.configured_by_user_id = user.id
                integration.configured_at = datetime.now(tz=ZoneInfo("UTC"))
                if integration.status == IntegrationStatus.NOT_CONNECTED.value:
                    pass
        if "enabled" in data:
            wants_enabled = bool(data["enabled"])
            if wants_enabled and not integration.secret_encrypted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot enable Discord without a webhook URL",
                )
            integration.enabled = wants_enabled
            if not wants_enabled:
                integration.status = IntegrationStatus.NOT_CONNECTED.value

        new_audit = {
            "enabled": integration.enabled,
            "has_webhook": bool(integration.secret_encrypted),
            "status": integration.status,
        }
        await self._write_audit(user, integration.id, old_audit, new_audit)
        await self.db.commit()
        await self.db.refresh(integration)
        return await self._to_read(integration)

    async def clear_webhook(
        self, organization_id: UUID, user: User
    ) -> DiscordIntegrationRead:
        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.DISCORD
        )
        old_audit = {
            "enabled": integration.enabled,
            "has_webhook": bool(integration.secret_encrypted),
        }
        integration.secret_encrypted = None
        integration.enabled = False
        integration.status = IntegrationStatus.NOT_CONNECTED.value
        integration.configured_by_user_id = user.id
        integration.configured_at = datetime.now(tz=ZoneInfo("UTC"))
        await self._write_audit(
            user,
            integration.id,
            old_audit,
            {"enabled": False, "has_webhook": False},
        )
        await self.db.commit()
        await self.db.refresh(integration)
        return await self._to_read(integration)

    async def send_test(
        self,
        organization_id: UUID,
        messaging_service,
    ) -> DiscordTestResult:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        integration = await self.repo.get_integration(
            organization_id, MessageChannel.DISCORD
        )
        if not integration or not integration.secret_encrypted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Discord webhook not configured",
            )

        now_utc = datetime.now(tz=ZoneInfo("UTC"))
        local_date = now_utc.astimezone(ZoneInfo(org.timezone)).date().isoformat()
        prefix = f"[Test] {local_date}\n\n"

        digest, _org = await messaging_service.build_preview_digest(
            organization_id, now_utc=now_utc
        )
        languages = messaging_service._languages(org)
        dispatcher = DiscordDispatcher(client=self._client)

        if digest.is_empty or not languages:
            body = f"Discord is connected for {org.name}"
            content = f"{prefix}{body}"
        else:
            parts = dispatcher.render(digest, languages)
            body = "\n\n".join(parts)
            content = f"{prefix}{body}"
            if len(content) > 2000:
                content = content[:1997] + "..."

        try:
            webhook_url = decrypt_secret(integration.secret_encrypted)
            await self._client.send_content(webhook_url, content)
            integration.status = IntegrationStatus.CONNECTED.value
            integration.last_success_at = now_utc
            integration.last_error = None
            integration.last_error_at = None
            await self.db.commit()
            return DiscordTestResult(ok=True, error=None)
        except Exception as exc:
            integration.status = IntegrationStatus.ERROR.value
            integration.last_error = str(exc)
            integration.last_error_at = now_utc
            await self.db.commit()
            return DiscordTestResult(ok=False, error=str(exc))