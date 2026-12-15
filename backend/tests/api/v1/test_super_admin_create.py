"""POST /api/v1/admin/super-admins: SUPER_ADMIN creates another SUPER_ADMIN."""
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.media.entity import AuditLog
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User

NEW_EMAIL = "new-superadmin@example.com"
INITIAL_PASSWORD = "initial-pass-123"


def _payload(**overrides):
    body = {
        "email": NEW_EMAIL,
        "full_name": "New Super Admin",
        "locale": "en",
        "password": INITIAL_PASSWORD,
    }
    body.update(overrides)
    return body


@pytest.fixture
def sent_emails(monkeypatch):
    """Capture outgoing emails instead of sending them."""
    sent: list = []

    class FakeBackend:
        async def send(self, message):
            sent.append(message)

    monkeypatch.setattr(settings, "EMAIL_ENABLED", True)
    monkeypatch.setattr(
        "app.services.admin_user_service.get_email_backend", lambda: FakeBackend()
    )
    return sent


class TestCreateSuperAdmin:
    """Tests for POST /api/v1/admin/super-admins"""

    async def test_super_admin_creates_super_admin(
        self, admin_client: AsyncClient, db_session: AsyncSession, sent_emails
    ):
        response = await admin_client.post(
            "/api/v1/admin/super-admins", json=_payload()
        )

        assert response.status_code == 201
        data = response.json()
        assert data["email"] == NEW_EMAIL
        assert data["global_role"] == GlobalRole.SUPER_ADMIN
        assert data["is_active"] is True
        assert data["email_verified"] is True
        assert data["must_change_password"] is True
        assert "password" not in data
        assert "hashed_password" not in data

        user = (
            await db_session.execute(select(User).where(User.email == NEW_EMAIL))
        ).scalar_one()
        assert user.global_role == GlobalRole.SUPER_ADMIN
        assert user.hashed_password != INITIAL_PASSWORD

    async def test_creates_audit_log_entry(
        self, admin_client: AsyncClient, db_session: AsyncSession, test_super_admin: dict, sent_emails
    ):
        response = await admin_client.post(
            "/api/v1/admin/super-admins", json=_payload()
        )
        assert response.status_code == 201
        new_id = response.json()["id"]

        entries = (
            await db_session.execute(
                select(AuditLog).where(
                    AuditLog.entity_type == "user",
                    AuditLog.action == "CREATE",
                )
            )
        ).scalars().all()
        matching = [e for e in entries if str(e.entity_id) == new_id]
        assert len(matching) == 1
        assert str(matching[0].user_id) == test_super_admin["id"]
        assert matching[0].new_data["global_role"] == GlobalRole.SUPER_ADMIN.value

    async def test_sends_notification_without_password(
        self, admin_client: AsyncClient, sent_emails
    ):
        response = await admin_client.post(
            "/api/v1/admin/super-admins", json=_payload()
        )
        assert response.status_code == 201

        assert len(sent_emails) == 1
        message = sent_emails[0]
        assert message.to_email == NEW_EMAIL
        assert INITIAL_PASSWORD not in message.body_html

    async def test_duplicate_email_returns_409(
        self, admin_client: AsyncClient, test_user: dict, sent_emails
    ):
        response = await admin_client.post(
            "/api/v1/admin/super-admins",
            json=_payload(email=test_user["email"]),
        )
        assert response.status_code == 409

    async def test_password_too_short_returns_422(
        self, admin_client: AsyncClient, sent_emails
    ):
        response = await admin_client.post(
            "/api/v1/admin/super-admins", json=_payload(password="short")
        )
        assert response.status_code == 422

    async def test_org_admin_forbidden(
        self, auth_client: AsyncClient, sent_emails
    ):
        """Non-superadmin callers (including org staff) cannot create superadmins."""
        response = await auth_client.post(
            "/api/v1/admin/super-admins", json=_payload()
        )
        assert response.status_code == 403

    async def test_regular_user_forbidden(
        self, client: AsyncClient, test_user: dict, sent_emails
    ):
        response = await client.post(
            "/api/v1/admin/super-admins",
            json=_payload(),
            headers={"X-User-ID": test_user["id"]},
        )
        assert response.status_code == 403

    async def test_unauthenticated_returns_401(self, client: AsyncClient, sent_emails):
        response = await client.post("/api/v1/admin/super-admins", json=_payload())
        assert response.status_code == 401
        assert sent_emails == []


class TestNewSuperAdminFirstLogin:
    """The created account signs in with the initial password and must change it."""

    async def test_login_then_forced_password_change(
        self,
        admin_client: AsyncClient,
        client: AsyncClient,
        db_session: AsyncSession,
        monkeypatch,
        sent_emails,
    ):
        monkeypatch.setattr(settings, "SUPERADMIN_MFA_REQUIRED", False)

        created = await admin_client.post(
            "/api/v1/admin/super-admins", json=_payload()
        )
        assert created.status_code == 201

        login = await client.post(
            "/api/v1/auth/login",
            json={"email": NEW_EMAIL, "password": INITIAL_PASSWORD},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        auth = {"Authorization": f"Bearer {token}"}

        me = await client.get("/api/v1/users/me", headers=auth)
        assert me.status_code == 200
        assert me.json()["must_change_password"] is True

        changed = await client.put(
            "/api/v1/users/me/password",
            json={
                "current_password": INITIAL_PASSWORD,
                "new_password": "a-new-password-456",
            },
            headers=auth,
        )
        assert changed.status_code == 200

        me_after = await client.get("/api/v1/users/me", headers=auth)
        assert me_after.json()["must_change_password"] is False
