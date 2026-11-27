"""API tests for Discord messaging integration."""
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import AuditLog

WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnop"


async def _add_webhook(client: AsyncClient, org_id: str, *, enabled: bool = False) -> str:
    response = await client.post(
        f"/api/v1/organizations/{org_id}/messaging/discord/webhooks",
        json={"label": "Announcements", "webhook_url": WEBHOOK},
    )
    assert response.status_code == 201
    webhook_id = response.json()["id"]
    if enabled:
        r2 = await client.put(
            f"/api/v1/organizations/{org_id}/messaging/integrations/discord",
            json={"enabled": True},
        )
        assert r2.status_code == 200
    return webhook_id


@pytest.mark.asyncio
async def test_discord_get_unauthorized_other_org(
    db_session: AsyncSession,
    test_organization: dict,
    test_user: dict,
):
    from app.core.database import get_db
    from app.main import app

    other_org = __import__("app.domain.organization.entity", fromlist=["Organization"]).Organization(
        id=uuid4(),
        name="Other",
        slug="other-discord",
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
            f"/api/v1/organizations/{other_org.id}/messaging/integrations/discord"
        )
    app.dependency_overrides.clear()
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_discord_invalid_webhook(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.post(
        f"/api/v1/organizations/{test_organization['id']}/messaging/discord/webhooks",
        json={"label": "Bad", "webhook_url": "https://example.com/hook"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_discord_enable_without_webhook(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.put(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/discord",
        json={"enabled": True},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_discord_save_masks_in_response(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.post(
        f"/api/v1/organizations/{test_organization['id']}/messaging/discord/webhooks",
        json={"label": "Main", "webhook_url": WEBHOOK},
    )
    assert response.status_code == 201
    body = response.json()
    assert WEBHOOK not in str(body)
    assert "••••" in (body.get("masked_url") or "")


@pytest.mark.asyncio
async def test_discord_audit_on_webhook_create(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    await org_admin_client.post(
        f"/api/v1/organizations/{test_organization['id']}/messaging/discord/webhooks",
        json={"label": "Main", "webhook_url": WEBHOOK},
    )
    result = await db_session.execute(
        select(AuditLog).where(AuditLog.entity_type == "org_discord_webhook")
    )
    rows = result.scalars().all()
    assert len(rows) >= 1
    assert WEBHOOK not in str(rows[-1].new_data)


@pytest.mark.asyncio
async def test_discord_get_super_admin_other_org(
    db_session: AsyncSession,
    admin_client: AsyncClient,
    test_organization: dict,
):
    response = await admin_client.get(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/discord"
    )
    assert response.status_code == 200
    assert response.json()["has_webhook"] is False


@pytest.mark.asyncio
async def test_discord_test_send_ok(
    org_admin_client: AsyncClient,
    test_organization: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    org_id = test_organization["id"]
    webhook_id = await _add_webhook(org_admin_client, org_id, enabled=True)

    class _OkClient:
        async def send_content(self, webhook_url: str, content: str) -> None:
            assert webhook_url == WEBHOOK
            assert "[Test]" in content

    monkeypatch.setattr(
        "app.services.messaging.discord_integration_service.DiscordWebhookClient",
        lambda: _OkClient(),
    )

    response = await org_admin_client.post(
        f"/api/v1/organizations/{org_id}/messaging/integrations/discord/test",
        json={"webhook_id": webhook_id},
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True


@pytest.mark.asyncio
async def test_schedule_stores_discord_webhook(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    org_id = test_organization["id"]
    webhook_id = await _add_webhook(org_admin_client, org_id)
    response = await org_admin_client.patch(
        f"/api/v1/organizations/{org_id}/messaging/messages/OPEN_SEAT_DIGEST",
        json={
            "channels": ["DISCORD"],
            "discord_webhook_id": webhook_id,
        },
    )
    assert response.status_code == 200
    assert response.json()["discord_webhook_id"] == webhook_id