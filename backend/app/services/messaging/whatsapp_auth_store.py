"""Encrypted WhatsApp session creds and signal keys in Postgres."""
from __future__ import annotations

import json
from typing import Any, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_secret, encrypt_secret
from app.domain.messaging.enums import MessageChannel
from app.infrastructure.messaging_repository import MessagingRepository


class WhatsappAuthStore:
    def __init__(self, db: AsyncSession) -> None:
        self.repo = MessagingRepository(db)

    async def get_creds(self, organization_id: UUID) -> Optional[dict[str, Any]]:
        integration = await self.repo.get_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        if not integration or not integration.secret_encrypted:
            return None
        raw = decrypt_secret(integration.secret_encrypted)
        return json.loads(raw)

    async def set_creds(
        self, organization_id: UUID, creds: Optional[dict[str, Any]]
    ) -> None:
        from app.domain.messaging.enums import MessageChannel

        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        if creds is None:
            integration.secret_encrypted = None
        else:
            integration.secret_encrypted = encrypt_secret(json.dumps(creds))
        await self.repo.db.flush()

    async def list_keys(
        self, organization_id: UUID, *, category: Optional[str] = None
    ) -> List[dict[str, Any]]:
        rows = await self.repo.get_whatsapp_keys(organization_id, category=category)
        result: list[dict[str, Any]] = []
        for row in rows:
            value = json.loads(decrypt_secret(row.value_encrypted))
            result.append(
                {
                    "category": row.category,
                    "key_id": row.key_id,
                    "value": value,
                }
            )
        return result

    async def set_key(
        self,
        organization_id: UUID,
        category: str,
        key_id: str,
        value: Optional[Any],
    ) -> None:
        if value is None:
            await self.repo.delete_whatsapp_key(organization_id, category, key_id)
            return
        encrypted = encrypt_secret(json.dumps(value))
        await self.repo.upsert_whatsapp_key(
            organization_id, category, key_id, encrypted
        )

    async def discard_session(self, organization_id: UUID) -> None:
        """Drop creds and keys so the next link starts with a fresh QR code."""
        await self.set_creds(organization_id, None)
        await self.clear_keys(organization_id)

    async def clear_keys(self, organization_id: UUID) -> None:
        await self.repo.delete_whatsapp_keys(organization_id)