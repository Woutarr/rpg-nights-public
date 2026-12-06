"""Admin-triggered password reset email."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_password_hash
from app.domain.media.entity import AuditLog
from app.domain.organization.entity import OrganizationMembership
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.domain.user.entity import User
from app.main import app


@pytest.fixture
async def member_client(db_session: AsyncSession, test_user: dict):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": test_user["id"]},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


class TestSuperAdminPasswordReset:
    async def test_send_password_reset_success(
        self,
        admin_client: AsyncClient,
        db_session: AsyncSession,
        test_user: dict,
    ):
        mock_backend = AsyncMock()
        with (
            patch("app.core.config.settings.EMAIL_ENABLED", True),
            patch(
                "app.services.password_reset_service.get_email_backend",
                return_value=mock_backend,
            ),
        ):
            response = await admin_client.post(
                f"/api/v1/admin/users/{test_user['id']}/password-reset"
            )

        assert response.status_code == 204
        mock_backend.send.assert_awaited_once()

        user = await db_session.get(User, UUID(test_user["id"]))
        assert user.password_reset_token is not None
        assert user.password_reset_sent_at is not None

        audit = (
            await db_session.execute(
                select(AuditLog).where(
                    AuditLog.action == "password_reset_email",
                    AuditLog.entity_id == UUID(test_user["id"]),
                )
            )
        ).scalar_one_or_none()
        assert audit is not None
        assert audit.organization_id is None

    async def test_send_password_reset_forbidden_for_org_admin(
        self, org_admin_client: AsyncClient, test_user: dict
    ):
        response = await org_admin_client.post(
            f"/api/v1/admin/users/{test_user['id']}/password-reset"
        )
        assert response.status_code == 403

    async def test_send_password_reset_pending_invite(
        self, admin_client: AsyncClient, db_session: AsyncSession
    ):
        user = User(
            id=uuid4(),
            email="pending@example.com",
            hashed_password=get_password_hash("x"),
            global_role=GlobalRole.USER,
            is_active=True,
            email_verified=False,
            invited_at=datetime.now(timezone.utc),
        )
        db_session.add(user)
        await db_session.commit()

        response = await admin_client.post(f"/api/v1/admin/users/{user.id}/password-reset")
        assert response.status_code == 400
        assert "invitation" in response.json()["detail"].lower()


class TestOrgMemberPasswordReset:
    async def test_org_admin_sends_reset_for_member(
        self,
        org_admin_client: AsyncClient,
        db_session: AsyncSession,
        test_organization: dict,
        second_test_user: dict,
    ):
        org_id = test_organization["id"]
        await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"user_id": second_test_user["id"], "role": "MEMBER"},
        )

        mock_backend = AsyncMock()
        with (
            patch("app.core.config.settings.EMAIL_ENABLED", True),
            patch(
                "app.services.password_reset_service.get_email_backend",
                return_value=mock_backend,
            ),
        ):
            response = await org_admin_client.post(
                f"/api/v1/organizations/{org_id}/members/"
                f"{second_test_user['id']}/password-reset"
            )

        assert response.status_code == 204
        mock_backend.send.assert_awaited_once()

        audit = (
            await db_session.execute(
                select(AuditLog).where(
                    AuditLog.action == "password_reset_email",
                    AuditLog.organization_id == UUID(org_id),
                )
            )
        ).scalar_one_or_none()
        assert audit is not None

    async def test_org_admin_cannot_reset_user_outside_org(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        test_user: dict,
    ):
        org_id = test_organization["id"]
        response = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/members/{test_user['id']}/password-reset"
        )
        assert response.status_code == 403

    async def test_org_admin_cannot_reset_super_admin_member(
        self,
        org_admin_client: AsyncClient,
        db_session: AsyncSession,
        test_organization: dict,
    ):
        org_uuid = UUID(test_organization["id"])
        super_member = User(
            id=uuid4(),
            email="supermember@example.com",
            hashed_password=get_password_hash("x"),
            global_role=GlobalRole.SUPER_ADMIN,
            is_active=True,
            email_verified=True,
        )
        db_session.add(super_member)
        await db_session.flush()
        db_session.add(
            OrganizationMembership(
                user_id=super_member.id,
                organization_id=org_uuid,
                role=OrganizationMembershipRole.MEMBER.value,
            )
        )
        await db_session.commit()

        response = await org_admin_client.post(
            f"/api/v1/organizations/{test_organization['id']}/members/"
            f"{super_member.id}/password-reset"
        )
        assert response.status_code == 403

    async def test_plain_member_forbidden(
        self,
        member_client: AsyncClient,
        test_organization: dict,
        second_test_user: dict,
    ):
        org_id = test_organization["id"]
        response = await member_client.post(
            f"/api/v1/organizations/{org_id}/members/"
            f"{second_test_user['id']}/password-reset"
        )
        assert response.status_code == 403

    async def test_inactive_user_rejected(
        self,
        org_admin_client: AsyncClient,
        db_session: AsyncSession,
        test_organization: dict,
    ):
        org_uuid = UUID(test_organization["id"])
        inactive = User(
            id=uuid4(),
            email="inactive@example.com",
            hashed_password=get_password_hash("x"),
            global_role=GlobalRole.USER,
            is_active=False,
            email_verified=True,
        )
        db_session.add(inactive)
        await db_session.flush()
        db_session.add(
            OrganizationMembership(
                user_id=inactive.id,
                organization_id=org_uuid,
                role=OrganizationMembershipRole.MEMBER.value,
            )
        )
        await db_session.commit()

        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            response = await org_admin_client.post(
                f"/api/v1/organizations/{test_organization['id']}/members/"
                f"{inactive.id}/password-reset"
            )
        assert response.status_code == 400