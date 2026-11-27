"""Super admin messaging API tests."""
from datetime import time
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret
from app.domain.media.entity import AuditLog
from app.domain.messaging.enums import IntegrationStatus, MessageChannel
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


@pytest.mark.asyncio
async def test_overview_masks_phone(
    admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    org_id = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(org_id, MessageChannel.WHATSAPP)
    integration.secret_encrypted = encrypt_secret("{}")
    integration.config = {"phone_number": "+31612345678"}
    await db_session.commit()

    res = await admin_client.get("/api/v1/admin/messaging/overview")
    assert res.status_code == 200
    row = next(r for r in res.json() if r["organization_id"] == test_organization["id"])
    masked = row["whatsapp_masked_phone"]
    assert masked
    assert "31612345678" not in masked.replace(" ", "").replace("*", "")
    assert "678" in masked


@pytest.mark.asyncio
async def test_update_target_group_and_send_time_audited(
    admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    org_id = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(org_id, MessageChannel.WHATSAPP)
    integration.secret_encrypted = encrypt_secret('{"registered":true}')
    integration.status = IntegrationStatus.CONNECTED.value
    integration.config = {"disclosure_ack_at": "x", "group_jid": "old@g.us"}
    await db_session.commit()

    class FakeSidecar:
        async def list_groups(self, organization_id: str):
            return {
                "groups": [
                    {
                        "jid": "new@g.us",
                        "name": "Announce",
                        "isCommunityAnnounce": True,
                        "selfIsAdmin": True,
                    }
                ]
            }

    monkeypatch.setattr(
        "app.services.messaging.whatsapp_integration_service.WhatsAppSidecarClient",
        lambda: FakeSidecar(),
    )

    res = await admin_client.put(
        f"/api/v1/admin/messaging/orgs/{test_organization['id']}/whatsapp/target",
        json={"group_jid": "new@g.us", "local_send_time": "16:30:00"},
    )
    assert res.status_code == 200
    assert res.json()["group_jid"] == "new@g.us"

    schedule = await repo.ensure_schedule(org_id)
    await db_session.refresh(schedule)
    assert schedule.local_send_time == time(16, 30)

    audits = (await db_session.execute(select(AuditLog))).scalars().all()
    assert any(
        a.entity_type == "org_channel_integration"
        and (a.new_data or {}).get("group_jid") == "new@g.us"
        for a in audits
    )


@pytest.mark.asyncio
async def test_admin_revoke_leaves_discord(
    admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    org_id = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    discord = await repo.ensure_integration(org_id, MessageChannel.DISCORD)
    discord.secret_encrypted = encrypt_secret(
        "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnop"
    )
    discord.enabled = True
    wa = await repo.ensure_integration(org_id, MessageChannel.WHATSAPP)
    wa.secret_encrypted = encrypt_secret('{"x":1}')
    await db_session.commit()
    discord_webhook = discord.secret_encrypted

    class FakeSidecar:
        async def logout(self, organization_id: str):
            return None

    monkeypatch.setattr(
        "app.services.messaging.whatsapp_integration_service.WhatsAppSidecarClient",
        lambda: FakeSidecar(),
    )

    res = await admin_client.post(
        f"/api/v1/admin/messaging/orgs/{test_organization['id']}/whatsapp/revoke"
    )
    assert res.status_code == 200
    await db_session.refresh(discord)
    assert discord.secret_encrypted == discord_webhook
    assert discord.enabled is True