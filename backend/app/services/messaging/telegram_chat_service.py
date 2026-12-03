"""CRUD for organisation Telegram chat destinations."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_secret
from app.domain.media.entity import AuditLog
from app.domain.messaging.entity import OrgTelegramChat
from app.domain.messaging.enums import MessageChannel
from app.domain.messaging.schemas import TelegramChatCreate, TelegramChatRead
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.infrastructure.telegram_client import TelegramBotClient, TelegramBotError
from app.services.messaging.telegram.token import validate_chat_id


class TelegramChatService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)
        self._client = TelegramBotClient()

    def _to_read(self, row: OrgTelegramChat) -> TelegramChatRead:
        return TelegramChatRead(
            id=row.id,
            label=row.label,
            chat_id=row.chat_id,
        )

    async def _require_bot_token(self, organization_id: UUID) -> str:
        integration = await self.repo.get_integration(
            organization_id, MessageChannel.TELEGRAM
        )
        if not integration or not integration.secret_encrypted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Telegram bot token is not configured",
            )
        try:
            return decrypt_secret(integration.secret_encrypted)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Stored Telegram token could not be decrypted",
            ) from exc

    async def list_chats(self, organization_id: UUID) -> list[TelegramChatRead]:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        rows = await self.repo.list_telegram_chats(organization_id)
        return [self._to_read(row) for row in rows]

    async def add_chat(
        self,
        organization_id: UUID,
        payload: TelegramChatCreate,
        user: User,
    ) -> TelegramChatRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        chat_id = payload.chat_id.strip()
        if not validate_chat_id(chat_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Telegram chat id",
            )
        label = payload.label.strip()
        if not label:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Label is required",
            )
        existing = await self.repo.list_telegram_chats(organization_id)
        if any(row.label.lower() == label.lower() for row in existing):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A chat with this label already exists",
            )

        token = await self._require_bot_token(organization_id)
        try:
            await self._client.get_chat(token, chat_id)
        except TelegramBotError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        row = OrgTelegramChat(
            organization_id=organization_id,
            label=label,
            chat_id=chat_id,
        )
        self.db.add(row)
        await self.db.flush()
        from app.services.audit_service import sanitize_audit_data

        self.db.add(
            AuditLog(
                user_id=user.id,
                organization_id=organization_id,
                action="CREATE",
                entity_type="org_telegram_chat",
                entity_id=row.id,
                old_data=None,
                new_data=sanitize_audit_data({"label": label, "chat_id": chat_id}),
            )
        )
        await self.db.commit()
        await self.db.refresh(row)
        return self._to_read(row)

    async def delete_chat(
        self,
        organization_id: UUID,
        chat_row_id: UUID,
        user: User,
    ) -> None:
        row = await self.repo.get_telegram_chat(organization_id, chat_row_id)
        if not row:
            raise HTTPException(status_code=404, detail="Chat not found")
        await self.repo.clear_schedules_telegram_chat(chat_row_id)
        from app.services.audit_service import sanitize_audit_data

        self.db.add(
            AuditLog(
                user_id=user.id,
                organization_id=organization_id,
                action="DELETE",
                entity_type="org_telegram_chat",
                entity_id=chat_row_id,
                old_data=sanitize_audit_data({"label": row.label, "chat_id": row.chat_id}),
                new_data=None,
            )
        )
        await self.db.delete(row)
        await self.db.commit()