"""CRUD for organisation Discord webhooks."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret
from app.domain.media.entity import AuditLog
from app.domain.messaging.entity import OrgDiscordWebhook
from app.domain.messaging.schemas import (
    DiscordWebhookCreate,
    DiscordWebhookRead,
)
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.discord.webhook import mask_webhook_url, validate_webhook_url


class DiscordWebhookService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)

    def _to_read(self, row: OrgDiscordWebhook) -> DiscordWebhookRead:
        from app.core.crypto import decrypt_secret

        masked = None
        try:
            plain = decrypt_secret(row.secret_encrypted)
            masked = mask_webhook_url(plain)
        except ValueError:
            masked = None
        return DiscordWebhookRead(
            id=row.id,
            label=row.label,
            masked_url=masked,
        )

    async def list_webhooks(self, organization_id: UUID) -> list[DiscordWebhookRead]:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        rows = await self.repo.list_discord_webhooks(organization_id)
        return [self._to_read(row) for row in rows]

    async def add_webhook(
        self,
        organization_id: UUID,
        payload: DiscordWebhookCreate,
        user: User,
    ) -> DiscordWebhookRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        url = payload.webhook_url.strip()
        if not validate_webhook_url(url):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Discord webhook URL",
            )
        label = payload.label.strip()
        if not label:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Label is required",
            )
        existing = await self.repo.list_discord_webhooks(organization_id)
        if any(row.label.lower() == label.lower() for row in existing):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A webhook with this label already exists",
            )
        row = OrgDiscordWebhook(
            organization_id=organization_id,
            label=label,
            secret_encrypted=encrypt_secret(url),
        )
        self.db.add(row)
        await self.db.flush()
        from app.services.audit_service import sanitize_audit_data

        self.db.add(
            AuditLog(
                user_id=user.id,
                organization_id=organization_id,
                action="CREATE",
                entity_type="org_discord_webhook",
                entity_id=row.id,
                old_data=None,
                new_data=sanitize_audit_data({"label": label, "has_secret": True}),
            )
        )
        await self.db.commit()
        await self.db.refresh(row)
        return self._to_read(row)

    async def delete_webhook(
        self,
        organization_id: UUID,
        webhook_id: UUID,
        user: User,
    ) -> None:
        row = await self.repo.get_discord_webhook(organization_id, webhook_id)
        if not row:
            raise HTTPException(status_code=404, detail="Webhook not found")
        await self.repo.clear_schedules_discord_webhook(webhook_id)
        from app.services.audit_service import sanitize_audit_data

        self.db.add(
            AuditLog(
                user_id=user.id,
                organization_id=organization_id,
                action="DELETE",
                entity_type="org_discord_webhook",
                entity_id=webhook_id,
                old_data=sanitize_audit_data({"label": row.label}),
                new_data=None,
            )
        )
        await self.db.delete(row)
        await self.db.commit()