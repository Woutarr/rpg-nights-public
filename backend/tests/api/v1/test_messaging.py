"""API tests for organisation messaging."""
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.enums import MessageType
from app.domain.organization.entity import Organization
from app.main import app
from app.core.database import get_db


@pytest.mark.asyncio
async def test_messages_requires_org_admin(
    db_session: AsyncSession,
    test_organization: dict,
    test_user: dict,
):
    other_org = Organization(
        id=uuid4(),
        name="Other",
        slug="other-org",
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
            f"/api/v1/organizations/{other_org.id}/messaging/messages"
        )
    app.dependency_overrides.clear()
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_messages_list_super_admin(
    admin_client: AsyncClient,
    test_organization: dict,
):
    response = await admin_client.get(
        f"/api/v1/organizations/{test_organization['id']}/messaging/messages"
    )
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    types = {item["message_type"] for item in body}
    assert MessageType.OPEN_SEAT_DIGEST.value in types
    assert MessageType.NEW_TABLES.value in types
    assert MessageType.DAY_BEFORE_REMINDER.value in types
    assert len(body) >= 5
    assert "languages" in body[0]
    assert "cadence" in body[0]


@pytest.mark.asyncio
async def test_message_schedule_validation(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.patch(
        f"/api/v1/organizations/{test_organization['id']}/messaging/messages/{MessageType.OPEN_SEAT_DIGEST.value}",
        json={"languages": []},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_weekly_cadence_requires_weekday(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.patch(
        f"/api/v1/organizations/{test_organization['id']}/messaging/messages/{MessageType.NEW_TABLES.value}",
        json={"cadence": "weekly", "languages": ["en"]},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_digest_preview_shape(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.get(
        f"/api/v1/organizations/{test_organization['id']}/messaging/open-seat-digest/preview"
    )
    assert response.status_code == 200
    body = response.json()
    assert "parts" in body
    assert "empty" in body
    assert body["empty"] is True