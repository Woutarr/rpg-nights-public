"""Superadmin TOTP login and JWT MFA claim."""
from uuid import uuid4

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, decode_token_payload, get_password_hash
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User


@pytest.fixture
def mfa_required(monkeypatch):
    monkeypatch.setattr(settings, "SUPERADMIN_MFA_REQUIRED", True)
    monkeypatch.setattr(settings, "DEBUG", False)


async def _superadmin(db_session: AsyncSession, *, enrolled: bool, secret: str | None = None):
    password = "superpass123"
    user = User(
        id=uuid4(),
        email="sa-mfa@example.com",
        hashed_password=get_password_hash(password),
        full_name="SA MFA",
        global_role=GlobalRole.SUPER_ADMIN,
        is_active=True,
        email_verified=True,
        totp_enabled=enrolled,
    )
    if enrolled and secret:
        from app.core.crypto import encrypt_secret

        user.totp_secret_encrypted = encrypt_secret(secret)
    db_session.add(user)
    await db_session.commit()
    return user, password


class TestSuperadminMfa:
    async def test_login_requires_mfa_step(self, client: AsyncClient, db_session, mfa_required):
        user, password = await _superadmin(db_session, enrolled=False)
        res = await client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": password},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["mfa_required"] is True
        assert data["mfa_token"]
        assert data.get("access_token") in (None, "")

    async def test_password_only_jwt_rejected_for_admin(
        self, client: AsyncClient, db_session, test_super_admin, mfa_required
    ):
        token = create_access_token(test_super_admin["id"], mfa_verified=False)
        res = await client.get(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 403

    async def test_enroll_and_verify(
        self, client: AsyncClient, db_session, mfa_required
    ):
        user, password = await _superadmin(db_session, enrolled=False)
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": password},
        )
        mfa_token = login.json()["mfa_token"]
        setup = await client.post(
            "/api/v1/auth/mfa/setup",
            json={"mfa_token": mfa_token},
        )
        assert setup.status_code == 200
        secret = setup.json()["manual_secret"]
        code = pyotp.TOTP(secret).now()
        verify = await client.post(
            "/api/v1/auth/mfa/setup/confirm",
            json={"mfa_token": mfa_token, "code": code},
        )
        assert verify.status_code == 200
        token = verify.json()["access_token"]
        payload = decode_token_payload(token)
        assert payload and payload.get("mfa") is True
        admin = await client.get(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert admin.status_code == 200

    async def test_mfa_disabled_when_debug_even_if_flag_enabled(
        self, client: AsyncClient, db_session, test_super_admin, monkeypatch
    ):
        monkeypatch.setattr(settings, "SUPERADMIN_MFA_REQUIRED", True)
        monkeypatch.setattr(settings, "DEBUG", True)
        from app.core.security import get_password_hash
        from sqlalchemy import select

        result = await db_session.execute(
            select(User).where(User.id == test_super_admin["id"])
        )
        user = result.scalar_one()
        user.hashed_password = get_password_hash("localpass123")
        await db_session.commit()

        res = await client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": "localpass123"},
        )
        assert res.status_code == 200
        assert res.json().get("access_token")
        assert res.json().get("mfa_required") is not True

    async def test_mfa_disabled_for_superadmin(
        self, client: AsyncClient, db_session, test_super_admin, monkeypatch
    ):
        monkeypatch.setattr(settings, "SUPERADMIN_MFA_REQUIRED", False)
        monkeypatch.setattr(settings, "DEBUG", False)
        from app.core.security import get_password_hash
        from sqlalchemy import select

        result = await db_session.execute(
            select(User).where(User.id == test_super_admin["id"])
        )
        user = result.scalar_one()
        user.hashed_password = get_password_hash("localpass123")
        await db_session.commit()

        res = await client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": "localpass123"},
        )
        assert res.status_code == 200
        assert res.json().get("access_token")