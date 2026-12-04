"""Optional TOTP enrollment and login for non-superadmin users."""
from uuid import uuid4

import pyotp
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import encrypt_secret
from app.core.security import decode_token_payload, get_password_hash
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from app.core.database import get_db
from app.main import app


PASSWORD = "userpass123"


async def _regular_user(db_session: AsyncSession, *, enrolled: bool = False, secret: str | None = None):
    user = User(
        id=uuid4(),
        email="player-mfa@example.com",
        hashed_password=get_password_hash(PASSWORD),
        full_name="Player MFA",
        global_role=GlobalRole.USER,
        is_active=True,
        email_verified=True,
        totp_enabled=enrolled,
    )
    if enrolled and secret:
        user.totp_secret_encrypted = encrypt_secret(secret)
    db_session.add(user)
    await db_session.commit()
    return user


@pytest.fixture
async def user_client(db_session: AsyncSession):
    user = await _regular_user(db_session)

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": str(user.id)},
    ) as ac:
        yield ac, user

    app.dependency_overrides.clear()


class TestAccountMfaEnrollment:
    async def test_enroll_from_settings(self, user_client):
        client, user = user_client
        status = await client.get("/api/v1/users/me/mfa")
        assert status.status_code == 200
        assert status.json()["enabled"] is False

        setup = await client.post(
            "/api/v1/users/me/mfa/setup",
            json={"current_password": PASSWORD},
        )
        assert setup.status_code == 200
        secret = setup.json()["manual_secret"]
        code = pyotp.TOTP(secret).now()
        confirm = await client.post(
            "/api/v1/users/me/mfa/confirm",
            json={"code": code},
        )
        assert confirm.status_code == 200
        assert len(confirm.json()["backup_codes"]) == 10

        status2 = await client.get("/api/v1/users/me/mfa")
        assert status2.json()["enabled"] is True
        assert status2.json()["can_disable"] is True

    async def test_wrong_password_rejected(self, user_client):
        client, _user = user_client
        res = await client.post(
            "/api/v1/users/me/mfa/setup",
            json={"current_password": "wrong"},
        )
        assert res.status_code == 400

    async def test_login_requires_mfa_when_enrolled(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        secret = pyotp.random_base32()
        user = await _regular_user(db_session, enrolled=True, secret=secret)
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": PASSWORD},
        )
        assert login.status_code == 200
        data = login.json()
        assert data["mfa_required"] is True
        assert data["totp_enrolled"] is True
        mfa_token = data["mfa_token"]
        code = pyotp.TOTP(secret).now()
        verify = await client.post(
            "/api/v1/auth/mfa/verify",
            json={"mfa_token": mfa_token, "code": code},
        )
        assert verify.status_code == 200
        assert verify.json()["access_token"]

    async def test_disable_restores_password_only_login(
        self, db_session: AsyncSession
    ):
        secret = pyotp.random_base32()
        user = await _regular_user(db_session, enrolled=False)

        async def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"X-User-ID": str(user.id)},
        ) as ac:
            setup = await ac.post(
                "/api/v1/users/me/mfa/setup",
                json={"current_password": PASSWORD},
            )
            secret = setup.json()["manual_secret"]
            await ac.post(
                "/api/v1/users/me/mfa/confirm",
                json={"code": pyotp.TOTP(secret).now()},
            )
            await ac.post(
                "/api/v1/users/me/mfa/disable",
                json={
                    "current_password": PASSWORD,
                    "code": pyotp.TOTP(secret).now(),
                },
            )
            login = await ac.post(
                "/api/v1/auth/login",
                json={"email": user.email, "password": PASSWORD},
            )

        app.dependency_overrides.clear()
        assert login.status_code == 200
        assert login.json().get("access_token")
        assert login.json().get("mfa_required") is not True

    async def test_remember_me_applied_after_mfa_verify(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        secret = pyotp.random_base32()
        user = await _regular_user(db_session, enrolled=True, secret=secret)
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": PASSWORD, "remember_me": True},
        )
        mfa_token = login.json()["mfa_token"]
        verify = await client.post(
            "/api/v1/auth/mfa/verify",
            json={"mfa_token": mfa_token, "code": pyotp.TOTP(secret).now()},
        )
        token = verify.json()["access_token"]
        payload = decode_token_payload(token)
        assert payload
        exp = payload["exp"]
        iat = payload["iat"]
        assert exp - iat >= settings.REMEMBER_ME_TOKEN_EXPIRE_DAYS * 24 * 3600 - 60


class TestForcedSuperadminDisable:
    async def test_superadmin_cannot_disable_when_enforced(
        self, db_session: AsyncSession, monkeypatch
    ):
        monkeypatch.setattr(settings, "SUPERADMIN_MFA_REQUIRED", True)
        monkeypatch.setattr(settings, "DEBUG", False)
        secret = pyotp.random_base32()
        user = User(
            id=uuid4(),
            email="sa-disable@example.com",
            hashed_password=get_password_hash(PASSWORD),
            full_name="SA",
            global_role=GlobalRole.SUPER_ADMIN,
            is_active=True,
            email_verified=True,
            totp_enabled=True,
        )
        user.totp_secret_encrypted = encrypt_secret(secret)
        db_session.add(user)
        await db_session.commit()

        async def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"X-User-ID": str(user.id)},
        ) as ac:
            status = await ac.get("/api/v1/users/me/mfa")
            assert status.json()["can_disable"] is False
            res = await ac.post(
                "/api/v1/users/me/mfa/disable",
                json={
                    "current_password": PASSWORD,
                    "code": pyotp.TOTP(secret).now(),
                },
            )
            assert res.status_code == 400

        app.dependency_overrides.clear()


class TestAdminResetMfa:
    async def test_admin_resets_non_superadmin(
        self, admin_client: AsyncClient, db_session: AsyncSession
    ):
        secret = pyotp.random_base32()
        user = await _regular_user(db_session, enrolled=True, secret=secret)
        res = await admin_client.post(f"/api/v1/admin/users/{user.id}/reset-mfa")
        assert res.status_code == 204

        await db_session.refresh(user)
        assert user.totp_enabled is False