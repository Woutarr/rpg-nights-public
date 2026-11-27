"""Tests for WhatsApp session attention handling."""
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import encrypt_secret
from app.domain.messaging.enums import IntegrationStatus, MessageChannel
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.whatsapp_attention import handle_whatsapp_sidecar_event


class _RecordingBackend:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, message) -> bool:
        self.sent.append(message.to_email)
        return True


@pytest.mark.asyncio
async def test_attention_email_sent_once(
    db_session: AsyncSession,
    test_organization: dict,
    test_org_admin: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    from uuid import UUID

    org_id = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(org_id, MessageChannel.WHATSAPP)
    integration.secret_encrypted = encrypt_secret("{}")
    integration.status = IntegrationStatus.CONNECTED.value
    integration.config = {}
    await db_session.commit()

    backend = _RecordingBackend()
    monkeypatch.setattr(
        "app.services.messaging.whatsapp_attention.get_email_backend",
        lambda: backend,
    )
    monkeypatch.setattr(settings, "EMAIL_ENABLED", True)

    await handle_whatsapp_sidecar_event(db_session, org_id, "disconnected")
    await handle_whatsapp_sidecar_event(db_session, org_id, "disconnected")

    assert len(backend.sent) == 1
    integration = await repo.get_integration(org_id, MessageChannel.WHATSAPP)
    assert integration.config.get("attention_notified_at")


@pytest.mark.asyncio
async def test_connected_clears_attention(
    db_session: AsyncSession,
    test_organization: dict,
):
    from uuid import UUID

    org_id = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(org_id, MessageChannel.WHATSAPP)
    integration.status = IntegrationStatus.NEEDS_ATTENTION.value
    integration.config = {"attention_notified_at": "2020-01-01T00:00:00+00:00"}
    await db_session.commit()

    await handle_whatsapp_sidecar_event(db_session, org_id, "connected")
    integration = await repo.get_integration(org_id, MessageChannel.WHATSAPP)
    assert integration.status == IntegrationStatus.CONNECTED.value
    assert "attention_notified_at" not in (integration.config or {})