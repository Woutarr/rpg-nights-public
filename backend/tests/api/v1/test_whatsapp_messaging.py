"""API tests for WhatsApp org messaging integration."""
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.enums import IntegrationStatus, MessageChannel
from app.infrastructure.messaging_repository import MessagingRepository


@pytest.mark.asyncio
async def test_whatsapp_org_isolation(
    db_session: AsyncSession,
    test_organization: dict,
    test_user: dict,
):
    from app.core.database import get_db
    from app.main import app

    other_org = __import__(
        "app.domain.organization.entity", fromlist=["Organization"]
    ).Organization(
        id=uuid4(),
        name="Other",
        slug="other-wa",
        is_public=True,
    )
    db_session.add(other_org)
    await db_session.commit()

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=__import__("httpx").ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": test_user["id"]},
    ) as client:
        response = await client.get(
            f"/api/v1/organizations/{other_org.id}/messaging/integrations/whatsapp"
        )
    app.dependency_overrides.clear()
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_whatsapp_disclosure_ack(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    res = await org_admin_client.post(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp/disclosure",
    )
    assert res.status_code == 200
    body = res.json()
    assert body["disclosure_acknowledged"] is True


@pytest.mark.asyncio
async def test_whatsapp_select_group_requires_admin(
    org_admin_client: AsyncClient,
    test_organization: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    await org_admin_client.post(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp/disclosure",
    )

    class FakeSidecar:
        async def list_groups(self, organization_id: str):
            return {
                "groups": [
                    {
                        "jid": "g1@g.us",
                        "name": "Announce",
                        "isCommunityAnnounce": True,
                        "selfIsAdmin": False,
                    }
                ]
            }

    monkeypatch.setattr(
        "app.services.messaging.whatsapp_integration_service.WhatsAppSidecarClient",
        lambda: FakeSidecar(),
    )

    res = await org_admin_client.put(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp/group",
        json={"group_jid": "g1@g.us"},
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_whatsapp_opt_out_keeps_session(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    from app.core.crypto import encrypt_secret

    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(
        __import__("uuid").UUID(test_organization["id"]),
        MessageChannel.WHATSAPP,
    )
    integration.secret_encrypted = encrypt_secret('{"registered":true}')
    integration.enabled = True
    integration.status = IntegrationStatus.CONNECTED.value
    integration.config = {"group_jid": "g@g.us", "disclosure_ack_at": "x"}
    await db_session.commit()

    res = await org_admin_client.put(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp",
        json={"enabled": False},
    )
    assert res.status_code == 200
    await db_session.refresh(integration)
    assert integration.secret_encrypted
    assert integration.enabled is False


@pytest.mark.asyncio
async def test_whatsapp_unlink_revoked(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.core.crypto import encrypt_secret

    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(
        __import__("uuid").UUID(test_organization["id"]),
        MessageChannel.WHATSAPP,
    )
    integration.secret_encrypted = encrypt_secret('{"registered":true}')
    await db_session.commit()

    class FakeSidecar:
        async def logout(self, organization_id: str):
            return None

    monkeypatch.setattr(
        "app.services.messaging.whatsapp_integration_service.WhatsAppSidecarClient",
        lambda: FakeSidecar(),
    )

    res = await org_admin_client.delete(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp",
    )
    assert res.status_code == 200
    assert res.json()["ui_status"] == "REVOKED"
    await db_session.refresh(integration)
    assert integration.secret_encrypted is None


@pytest.mark.asyncio
async def test_whatsapp_unlink_does_not_touch_discord(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    from uuid import UUID
    from app.core.crypto import encrypt_secret

    org_uuid = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    discord = await repo.ensure_integration(org_uuid, MessageChannel.DISCORD)
    discord.secret_encrypted = encrypt_secret(
        "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnop"
    )
    discord.enabled = True
    wa = await repo.ensure_integration(org_uuid, MessageChannel.WHATSAPP)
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

    await org_admin_client.delete(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp",
    )
    await db_session.refresh(discord)
    assert discord.secret_encrypted == discord_webhook
    assert discord.enabled is True


@pytest.mark.asyncio
async def test_whatsapp_org_admin_opt_in_clears_override(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    from uuid import UUID

    from sqlalchemy import select

    from app.core.crypto import encrypt_secret
    from app.domain.media.entity import AuditLog

    org_id = UUID(test_organization["id"])
    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(org_id, MessageChannel.WHATSAPP)
    integration.secret_encrypted = encrypt_secret('{"registered":true}')
    integration.enabled = False
    integration.status = IntegrationStatus.CONNECTED.value
    integration.config = {
        "group_jid": "g@g.us",
        "disclosure_ack_at": "x",
        "opted_out_by_override": True,
        "opted_out_override_at": "2020-01-01T00:00:00+00:00",
    }
    await db_session.commit()

    res = await org_admin_client.put(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp",
        json={"enabled": True},
    )
    assert res.status_code == 200
    assert res.json()["override_opted_out"] is False
    assert res.json()["enabled"] is True

    await db_session.refresh(integration)
    assert not (integration.config or {}).get("opted_out_by_override")

    audits = (await db_session.execute(select(AuditLog))).scalars().all()
    assert any(
        (a.new_data or {}).get("override_opted_out") is False
        and (a.new_data or {}).get("enabled_by_org_admin") is True
        for a in audits
    )


@pytest.mark.asyncio
async def test_whatsapp_ui_status_mid_link_not_opted_out(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    from app.core.crypto import encrypt_secret
    from uuid import UUID

    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(
        UUID(test_organization["id"]),
        MessageChannel.WHATSAPP,
    )
    integration.secret_encrypted = encrypt_secret('{"registered":false}')
    integration.enabled = False
    integration.status = IntegrationStatus.NOT_CONNECTED.value
    integration.config = {"disclosure_ack_at": "2020-01-01T00:00:00+00:00"}
    await db_session.commit()

    res = await org_admin_client.get(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp"
    )
    assert res.status_code == 200
    assert res.json()["ui_status"] == "NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_whatsapp_opt_out_still_shows_opted_out_ui(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    from app.core.crypto import encrypt_secret
    from uuid import UUID

    repo = MessagingRepository(db_session)
    integration = await repo.ensure_integration(
        UUID(test_organization["id"]),
        MessageChannel.WHATSAPP,
    )
    integration.secret_encrypted = encrypt_secret('{"registered":true}')
    integration.enabled = False
    integration.status = IntegrationStatus.CONNECTED.value
    integration.config = {
        "group_jid": "g@g.us",
        "disclosure_ack_at": "x",
        "phone_number": "31600000000",
    }
    await db_session.commit()

    res = await org_admin_client.get(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/whatsapp"
    )
    assert res.status_code == 200
    assert res.json()["ui_status"] == "OPTED_OUT"