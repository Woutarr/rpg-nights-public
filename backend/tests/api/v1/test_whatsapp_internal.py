"""Internal WhatsApp auth API tests."""
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.domain.messaging.enums import IntegrationStatus, MessageChannel, MessageType
from app.domain.messaging.schemas import (
    MessageScheduleUpdate,
    WhatsAppGroupCandidate,
    WhatsAppLinkStart,
)
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.messaging_service import MessagingService
from app.services.messaging.whatsapp_integration_service import (
    WhatsAppIntegrationService,
)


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

def _internal_headers() -> dict:
    return {"X-Internal-Token": settings.WHATSAPP_INTERNAL_TOKEN}


@pytest.mark.asyncio
async def test_new_key_gets_updated_at(
    client: AsyncClient, test_organization: dict, db_session: AsyncSession
):
    """The migration declares updated_at NOT NULL, so an insert must not send NULL."""
    org_id = test_organization["id"]
    await client.put(
        f"/internal/whatsapp/{org_id}/keys",
        headers=_internal_headers(),
        json={"category": "pre-key", "key_id": "1", "value": {"a": 1}},
    )

    rows = await MessagingRepository(db_session).get_whatsapp_keys(UUID(org_id))
    assert rows[0].updated_at is not None


@pytest.mark.asyncio
async def test_key_value_may_be_a_string(
    client: AsyncClient, test_organization: dict
):
    org_id = test_organization["id"]
    url = f"/internal/whatsapp/{org_id}/keys"
    put = await client.put(
        url,
        headers=_internal_headers(),
        json={"category": "lid-mapping", "key_id": "1", "value": "12345"},
    )
    assert put.status_code == 200

    listed = await client.get(url, headers=_internal_headers())
    assert listed.json()["keys"][0]["value"] == "12345"


@pytest.mark.asyncio
async def test_null_value_deletes_only_that_key(
    client: AsyncClient, test_organization: dict
):
    org_id = test_organization["id"]
    url = f"/internal/whatsapp/{org_id}/keys"
    for key_id in ("1", "2"):
        await client.put(
            url,
            headers=_internal_headers(),
            json={"category": "pre-key", "key_id": key_id, "value": {"a": 1}},
        )

    put = await client.put(
        url,
        headers=_internal_headers(),
        json={"category": "pre-key", "key_id": "1", "value": None},
    )
    assert put.status_code == 200

    listed = await client.get(url, headers=_internal_headers())
    assert [k["key_id"] for k in listed.json()["keys"]] == ["2"]


async def _linked_integration(
    client: AsyncClient, db_session: AsyncSession, org_id: str
):
    """Store creds and one key, as a linked session would have."""
    await client.put(
        f"/internal/whatsapp/{org_id}/creds",
        headers=_internal_headers(),
        json={"creds": {"registered": True}},
    )
    await client.put(
        f"/internal/whatsapp/{org_id}/keys",
        headers=_internal_headers(),
        json={"category": "session", "key_id": "1", "value": {"a": 1}},
    )
    repo = MessagingRepository(db_session)
    integration = await repo.get_integration(UUID(org_id), MessageChannel.WHATSAPP)
    integration.status = IntegrationStatus.CONNECTED.value
    integration.config = {"phone_number": "31600000000"}
    await db_session.commit()
    return integration


@pytest.mark.asyncio
async def test_logged_out_event_discards_dead_session(
    client: AsyncClient, test_organization: dict, db_session: AsyncSession
):
    org_id = test_organization["id"]
    integration = await _linked_integration(client, db_session, org_id)

    await client.post(
        f"/internal/whatsapp/{org_id}/events",
        headers=_internal_headers(),
        json={"event": "logged_out"},
    )

    await db_session.refresh(integration)
    assert integration.status == IntegrationStatus.NEEDS_ATTENTION.value
    assert integration.secret_encrypted is None
    assert "phone_number" not in integration.config
    repo = MessagingRepository(db_session)
    assert await repo.get_whatsapp_keys(UUID(org_id)) == []


@pytest.mark.asyncio
async def test_disconnected_event_keeps_session(
    client: AsyncClient, test_organization: dict, db_session: AsyncSession
):
    org_id = test_organization["id"]
    integration = await _linked_integration(client, db_session, org_id)

    await client.post(
        f"/internal/whatsapp/{org_id}/events",
        headers=_internal_headers(),
        json={"event": "disconnected"},
    )

    await db_session.refresh(integration)
    assert integration.secret_encrypted
    repo = MessagingRepository(db_session)
    assert len(await repo.get_whatsapp_keys(UUID(org_id))) == 1


class _FakeSidecar:
    async def start_link(self, organization_id, *, method, phone=None):
        return {"state": "linking"}


async def _start_link(db_session: AsyncSession, org_id: str, user_id: str) -> None:
    user = await db_session.get(User, UUID(user_id))
    await WhatsAppIntegrationService(db_session, sidecar=_FakeSidecar()).start_link(
        UUID(org_id), WhatsAppLinkStart(method="qr"), user
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status", [IntegrationStatus.NEEDS_ATTENTION, IntegrationStatus.REVOKED]
)
async def test_start_link_discards_stale_session(
    client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    test_user: dict,
    status: IntegrationStatus,
):
    org_id = test_organization["id"]
    integration = await _linked_integration(client, db_session, org_id)
    integration.status = status.value
    integration.config = {
        "disclosure_ack_at": "2026-01-01T00:00:00+00:00",
        "revoked_at": "2026-01-02T00:00:00+00:00",
        "phone_number": "31600000000",
    }
    await db_session.commit()

    await _start_link(db_session, org_id, test_user["id"])

    await db_session.refresh(integration)
    assert integration.secret_encrypted is None
    assert integration.status == IntegrationStatus.NOT_CONNECTED.value
    assert "revoked_at" not in integration.config
    assert "phone_number" not in integration.config
    repo = MessagingRepository(db_session)
    assert await repo.get_whatsapp_keys(UUID(org_id)) == []


@pytest.mark.asyncio
async def test_start_link_keeps_connected_session(
    client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    test_user: dict,
):
    org_id = test_organization["id"]
    integration = await _linked_integration(client, db_session, org_id)
    integration.config = {"disclosure_ack_at": "2026-01-01T00:00:00+00:00"}
    await db_session.commit()

    await _start_link(db_session, org_id, test_user["id"])

    await db_session.refresh(integration)
    assert integration.secret_encrypted


def test_group_candidate_keeps_participant_count():
    candidate = WhatsAppGroupCandidate.model_validate(
        {"jid": "1@g.us", "name": "Club", "participantCount": 40}
    )
    assert candidate.model_dump()["participantCount"] == 40


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status, listed",
    [
        (IntegrationStatus.CONNECTED, True),
        (IntegrationStatus.ERROR, True),
        (IntegrationStatus.NEEDS_ATTENTION, True),
        (IntegrationStatus.NOT_CONNECTED, False),
    ],
)
async def test_linked_orgs_includes_sessions_to_restore(
    client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    status: IntegrationStatus,
    listed: bool,
):
    org_id = test_organization["id"]
    integration = await _linked_integration(client, db_session, org_id)
    integration.status = status.value
    await db_session.commit()

    response = await client.get(
        "/internal/whatsapp/linked-orgs", headers=_internal_headers()
    )

    assert (org_id in response.json()["organization_ids"]) is listed


@pytest.mark.asyncio
async def test_unchanged_group_can_be_saved_while_disconnected(
    test_organization: dict, db_session: AsyncSession, test_user: dict
):
    """The form resends the saved group, so it must not require a live session."""
    org_id = UUID(test_organization["id"])
    service = MessagingService(db_session)
    schedule = await service.repo.ensure_schedule(org_id, MessageType.NEW_TABLES)
    schedule.whatsapp_group_jid = "1@g.us"
    schedule.whatsapp_group_name = "Club"
    await db_session.commit()

    user = await db_session.get(User, UUID(test_user["id"]))
    result = await service.update_message(
        org_id,
        MessageType.NEW_TABLES,
        MessageScheduleUpdate(whatsapp_group_jid="1@g.us", languages=["nl"]),
        user,
    )

    assert result.whatsapp_group_name == "Club"
    assert result.languages == ["nl"]
