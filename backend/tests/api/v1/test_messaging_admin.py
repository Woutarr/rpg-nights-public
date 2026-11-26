"""Super admin messaging API tests."""
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret
from app.domain.media.entity import AuditLog
from app.domain.messaging.enums import MessageChannel
from app.infrastructure.messaging_repository import MessagingRepository


@pytest.mark.asyncio
async def test_admin_overview_forbidden(org_admin_client: AsyncClient):
    res = await org_admin_client.get("/api/v1/admin/messaging/overview")
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_request_and_cancel_setup(
    admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    org_id = test_organization["id"]
    res = await admin_client.post(
        f"/api/v1/admin/messaging/orgs/{org_id}/whatsapp/setup-request"
    )
    assert res.status_code == 204
    repo = MessagingRepository(db_session)
    integration = await repo.get_integration(UUID(org_id), MessageChannel.WHATSAPP)
    assert integration.config.get("setup_requested_at")

    res = await admin_client.delete(
        f"/api/v1/admin/messaging/orgs/{org_id}/whatsapp/setup-request"
    )
    assert res.status_code == 204
    await db_session.refresh(integration)
    assert not integration.config.get("setup_requested_at")


@pytest.mark.asyncio
async def test_request_setup_conflict_when_linked(
    admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    org_id = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(org_id, MessageChannel.WHATSAPP)
    integration.secret_encrypted = encrypt_secret("{}")
    await db_session.commit()
    res = await admin_client.post(
        f"/api/v1/admin/messaging/orgs/{test_organization['id']}/whatsapp/setup-request"
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_override_opt_out_audited(
    admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    org_id = test_organization["id"]
    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(UUID(org_id), MessageChannel.WHATSAPP)
    integration.secret_encrypted = encrypt_secret("{}")
    integration.enabled = True
    integration.config = {"group_jid": "g@g.us"}
    await db_session.commit()

    res = await admin_client.post(
        f"/api/v1/admin/messaging/orgs/{org_id}/whatsapp/opt-out"
    )
    assert res.status_code == 200
    assert res.json()["override_opted_out"] is True
    result = await db_session.execute(select(AuditLog))
    assert result.scalars().all()