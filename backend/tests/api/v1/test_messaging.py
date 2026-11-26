"""API tests for organisation messaging."""
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import OrganizationMembershipRole
from app.domain.user.entity import User
from app.main import app
from app.core.database import get_db


@pytest.mark.asyncio
async def test_messaging_settings_requires_org_admin(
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
            f"/api/v1/organizations/{other_org.id}/messaging/settings"
        )
    app.dependency_overrides.clear()
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_messaging_settings_super_admin(
    admin_client: AsyncClient,
    test_organization: dict,
):
    response = await admin_client.get(
        f"/api/v1/organizations/{test_organization['id']}/messaging/settings"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message_lang_en"] is True
    assert body["local_send_time"]


@pytest.mark.asyncio
async def test_messaging_settings_validation(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.put(
        f"/api/v1/organizations/{test_organization['id']}/messaging/settings",
        json={"message_lang_en": False, "message_lang_nl": False},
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


@pytest.mark.asyncio
async def test_org_admin_can_access_own_org(
    db_session: AsyncSession,
    test_organization: dict,
):
    user = User(
        id=uuid4(),
        email="oa@example.com",
        hashed_password="x",
        full_name="OA",
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=user.id,
            organization_id=__import__("uuid").UUID(test_organization["id"]),
            role=OrganizationMembershipRole.ADMIN.value,
        )
    )
    await db_session.commit()

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=__import__("httpx").ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": str(user.id)},
    ) as client:
        response = await client.get(
            f"/api/v1/organizations/{test_organization['id']}/messaging/open-seat-digest/preview"
        )
    app.dependency_overrides.clear()
    assert response.status_code == 200