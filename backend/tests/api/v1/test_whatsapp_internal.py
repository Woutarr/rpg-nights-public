"""Internal WhatsApp auth API tests."""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.domain.messaging.enums import MessageChannel
from app.infrastructure.messaging_repository import MessagingRepository


@pytest.mark.asyncio
async def test_internal_rejects_bad_token(client: AsyncClient):
    response = await client.get(
        "/internal/whatsapp/linked-orgs",
        headers={"X-Internal-Token": "wrong"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_creds_round_trip(
    client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
):
    org_id = test_organization["id"]
    headers = {"X-Internal-Token": settings.WHATSAPP_INTERNAL_TOKEN}
    creds = {"noiseKey": {"private": "x"}, "registered": False}
    put = await client.put(
        f"/internal/whatsapp/{org_id}/creds",
        headers=headers,
        json={"creds": creds},
    )
    assert put.status_code == 200

    get = await client.get(f"/internal/whatsapp/{org_id}/creds", headers=headers)
    assert get.status_code == 200
    assert get.json()["creds"]["noiseKey"]["private"] == "x"

    from uuid import UUID

    repo = MessagingRepository(db_session)
    integration = await repo.get_integration(UUID(org_id), MessageChannel.WHATSAPP)
    assert integration and integration.secret_encrypted
    assert "x" in decrypt_secret(integration.secret_encrypted)


@pytest.mark.asyncio
async def test_keys_round_trip(client: AsyncClient, test_organization: dict):
    org_id = test_organization["id"]
    headers = {"X-Internal-Token": settings.WHATSAPP_INTERNAL_TOKEN}
    await client.put(
        f"/internal/whatsapp/{org_id}/keys",
        headers=headers,
        json={"category": "session", "key_id": "1", "value": {"a": 1}},
    )
    listed = await client.get(f"/internal/whatsapp/{org_id}/keys", headers=headers)
    assert listed.status_code == 200
    keys = listed.json()["keys"]
    assert len(keys) == 1
    assert keys[0]["value"]["a"] == 1