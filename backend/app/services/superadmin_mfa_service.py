"""TOTP enrollment and verification for user accounts."""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

import pyotp
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.security import (
    create_access_token,
    create_mfa_pending_token,
    decode_mfa_pending_token,
    get_password_hash,
    mfa_pending_remember_me,
    verify_password,
)
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from app.domain.user.totp_backup_code import UserTotpBackupCode
from app.services.audit_service import AuditService


BACKUP_CODE_COUNT = 10
TOTP_ISSUER = "Structura Ludis"


class MfaError(Exception):
    """Base MFA error with a safe client message."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


@dataclass
class MfaPendingLogin:
    mfa_token: str
    totp_enrolled: bool


@dataclass
class MfaSetupStart:
    provisioning_uri: str
    manual_secret: str


@dataclass
class MfaVerifyResult:
    access_token: str
    backup_codes: list[str] | None = None


@dataclass
class MfaStatus:
    enabled: bool
    unused_backup_codes: int
    can_disable: bool


@dataclass
class MfaAccountConfirmResult:
    backup_codes: list[str]


class SuperadminMfaService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def mfa_required_for(user: User) -> bool:
        if user.totp_enabled:
            return True
        return (
            settings.superadmin_mfa_enforced()
            and user.global_role == GlobalRole.SUPER_ADMIN
        )

    @staticmethod
    def can_disable_mfa(user: User) -> bool:
        if not user.totp_enabled:
            return True
        if (
            settings.superadmin_mfa_enforced()
            and user.global_role == GlobalRole.SUPER_ADMIN
        ):
            return False
        return True

    def _access_token_for_user(
        self, user: User, *, mfa_verified: bool, remember_me: bool = False
    ) -> str:
        expires_delta = None
        if remember_me:
            expires_delta = timedelta(days=settings.REMEMBER_ME_TOKEN_EXPIRE_DAYS)
        return create_access_token(
            str(user.id),
            expires_delta=expires_delta,
            mfa_verified=mfa_verified,
        )

    def issue_pending_login(
        self, user: User, *, remember_me: bool = False
    ) -> MfaPendingLogin:
        return MfaPendingLogin(
            mfa_token=create_mfa_pending_token(
                str(user.id), remember_me=remember_me
            ),
            totp_enrolled=bool(user.totp_enabled),
        )

    async def _user_from_mfa_token(self, mfa_token: str) -> User:
        user_id = decode_mfa_pending_token(mfa_token)
        if not user_id:
            raise MfaError("Invalid or expired MFA session")
        try:
            uid = UUID(user_id)
        except ValueError as exc:
            raise MfaError("Invalid or expired MFA session") from exc
        result = await self.db.execute(select(User).where(User.id == uid))
        user = result.scalar_one_or_none()
        if not user or not user.is_active:
            raise MfaError("Invalid or expired MFA session")
        return user

    async def start_setup(self, mfa_token: str) -> MfaSetupStart:
        user = await self._user_from_mfa_token(mfa_token)
        if user.totp_enabled:
            raise MfaError("Authenticator is already enrolled")

        secret = pyotp.random_base32()
        user.totp_secret_encrypted = encrypt_secret(secret)
        await self.db.flush()

        totp = pyotp.TOTP(secret)
        provisioning_uri = totp.provisioning_uri(
            name=user.email,
            issuer_name=TOTP_ISSUER,
        )
        return MfaSetupStart(
            provisioning_uri=provisioning_uri,
            manual_secret=secret,
        )

    def _decrypt_totp_secret(self, user: User) -> str:
        if not user.totp_secret_encrypted:
            raise MfaError("Authenticator is not set up")
        return decrypt_secret(user.totp_secret_encrypted)

    def _verify_totp_code(self, user: User, code: str) -> bool:
        secret = self._decrypt_totp_secret(user)
        totp = pyotp.TOTP(secret)
        return totp.verify(code.strip().replace(" ", ""), valid_window=1)

    async def confirm_setup(self, mfa_token: str, code: str) -> MfaVerifyResult:
        user = await self._user_from_mfa_token(mfa_token)
        if user.totp_enabled:
            raise MfaError("Authenticator is already enrolled")
        if not user.totp_secret_encrypted:
            raise MfaError("Start MFA setup before confirming")
        if not self._verify_totp_code(user, code):
            raise MfaError("Invalid authenticator code")

        user.totp_enabled = True
        backup_codes = await self._replace_backup_codes(user)
        await self.db.flush()

        remember = mfa_pending_remember_me(mfa_token)
        token = self._access_token_for_user(user, mfa_verified=True, remember_me=remember)
        return MfaVerifyResult(access_token=token, backup_codes=backup_codes)

    async def _replace_backup_codes(self, user: User) -> list[str]:
        await self.db.execute(
            delete(UserTotpBackupCode).where(UserTotpBackupCode.user_id == user.id)
        )
        plain_codes: list[str] = []
        for _ in range(BACKUP_CODE_COUNT):
            raw = secrets.token_hex(4).upper()
            plain = f"{raw[:4]}-{raw[4:]}"
            plain_codes.append(plain)
            self.db.add(
                UserTotpBackupCode(
                    user_id=user.id,
                    code_hash=get_password_hash(plain),
                )
            )
        return plain_codes

    async def verify_login(self, mfa_token: str, code: str) -> MfaVerifyResult:
        user = await self._user_from_mfa_token(mfa_token)
        if not user.totp_enabled:
            raise MfaError("Complete authenticator setup first")

        remember = mfa_pending_remember_me(mfa_token)
        normalized = code.strip().replace(" ", "")
        if self._verify_totp_code(user, normalized):
            token = self._access_token_for_user(
                user, mfa_verified=True, remember_me=remember
            )
            return MfaVerifyResult(access_token=token)

        if await self._consume_backup_code(user, normalized):
            token = self._access_token_for_user(
                user, mfa_verified=True, remember_me=remember
            )
            return MfaVerifyResult(access_token=token)

        raise MfaError("Invalid authenticator or backup code")

    async def _consume_backup_code(self, user: User, code: str) -> bool:
        result = await self.db.execute(
            select(UserTotpBackupCode).where(
                UserTotpBackupCode.user_id == user.id,
                UserTotpBackupCode.used_at.is_(None),
            )
        )
        for row in result.scalars().all():
            if verify_password(code, row.code_hash):
                row.used_at = datetime.now(timezone.utc)
                await self.db.flush()
                return True
        return False

    def _verify_user_password(self, user: User, password: str) -> None:
        if not verify_password(password, user.hashed_password):
            raise MfaError("Current password is incorrect")

    async def _unused_backup_code_count(self, user: User) -> int:
        result = await self.db.execute(
            select(UserTotpBackupCode).where(
                UserTotpBackupCode.user_id == user.id,
                UserTotpBackupCode.used_at.is_(None),
            )
        )
        return len(result.scalars().all())

    async def get_status(self, user: User) -> MfaStatus:
        unused = await self._unused_backup_code_count(user) if user.totp_enabled else 0
        return MfaStatus(
            enabled=bool(user.totp_enabled),
            unused_backup_codes=unused,
            can_disable=self.can_disable_mfa(user),
        )

    def _provisioning_for_user(self, user: User, secret: str) -> MfaSetupStart:
        totp = pyotp.TOTP(secret)
        provisioning_uri = totp.provisioning_uri(
            name=user.email,
            issuer_name=TOTP_ISSUER,
        )
        return MfaSetupStart(
            provisioning_uri=provisioning_uri,
            manual_secret=secret,
        )

    async def start_setup_for_account(self, user: User, password: str) -> MfaSetupStart:
        self._verify_user_password(user, password)
        if user.totp_enabled:
            raise MfaError("Authenticator is already enrolled")

        secret = pyotp.random_base32()
        user.totp_secret_encrypted = encrypt_secret(secret)
        await self.db.flush()
        return self._provisioning_for_user(user, secret)

    async def confirm_setup_for_account(
        self, user: User, code: str
    ) -> MfaAccountConfirmResult:
        if user.totp_enabled:
            raise MfaError("Authenticator is already enrolled")
        if not user.totp_secret_encrypted:
            raise MfaError("Start MFA setup before confirming")
        if not self._verify_totp_code(user, code):
            raise MfaError("Invalid authenticator code")

        user.totp_enabled = True
        backup_codes = await self._replace_backup_codes(user)
        await self.db.flush()
        return MfaAccountConfirmResult(backup_codes=backup_codes)

    async def _verify_totp_or_backup(self, user: User, code: str) -> None:
        normalized = code.strip().replace(" ", "")
        if self._verify_totp_code(user, normalized):
            return
        if await self._consume_backup_code(user, normalized):
            return
        raise MfaError("Invalid authenticator or backup code")

    async def disable_for_account(
        self, user: User, password: str, code: str
    ) -> None:
        if not user.totp_enabled:
            raise MfaError("Authenticator is not enrolled")
        if not self.can_disable_mfa(user):
            raise MfaError("Two-factor authentication is required for this account")
        self._verify_user_password(user, password)
        await self._verify_totp_or_backup(user, code)

        user.totp_enabled = False
        user.totp_secret_encrypted = None
        await self.db.execute(
            delete(UserTotpBackupCode).where(UserTotpBackupCode.user_id == user.id)
        )
        await self.db.flush()

    async def regenerate_backup_codes_for_account(
        self, user: User, password: str, code: str
    ) -> MfaAccountConfirmResult:
        if not user.totp_enabled:
            raise MfaError("Authenticator is not enrolled")
        self._verify_user_password(user, password)
        await self._verify_totp_or_backup(user, code)
        backup_codes = await self._replace_backup_codes(user)
        await self.db.flush()
        return MfaAccountConfirmResult(backup_codes=backup_codes)

    async def reset_totp_for_user(
        self,
        *,
        actor: User,
        target: User,
    ) -> None:
        old = {"totp_enabled": target.totp_enabled}
        target.totp_enabled = False
        target.totp_secret_encrypted = None
        await self.db.execute(
            delete(UserTotpBackupCode).where(UserTotpBackupCode.user_id == target.id)
        )
        await self.db.flush()

        audit = AuditService(self.db)
        await audit.record_platform_action(
            actor_id=actor.id,
            action="superadmin.mfa_reset",
            entity_type="user",
            entity_id=target.id,
            old_data=old,
            new_data={"totp_enabled": False},
        )