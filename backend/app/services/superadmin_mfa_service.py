"""TOTP enrollment and verification for SUPER_ADMIN accounts."""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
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


class SuperadminMfaService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def mfa_required_for(user: User) -> bool:
        return settings.superadmin_mfa_enforced() and user.global_role == GlobalRole.SUPER_ADMIN

    def issue_pending_login(self, user: User) -> MfaPendingLogin:
        return MfaPendingLogin(
            mfa_token=create_mfa_pending_token(str(user.id)),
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
        if user.global_role != GlobalRole.SUPER_ADMIN:
            raise MfaError("MFA is not available for this account")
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

        token = create_access_token(str(user.id), mfa_verified=True)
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

        normalized = code.strip().replace(" ", "")
        if self._verify_totp_code(user, normalized):
            token = create_access_token(str(user.id), mfa_verified=True)
            return MfaVerifyResult(access_token=token)

        if await self._consume_backup_code(user, normalized):
            token = create_access_token(str(user.id), mfa_verified=True)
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

    async def reset_totp_for_user(
        self,
        *,
        actor: User,
        target: User,
    ) -> None:
        if target.global_role != GlobalRole.SUPER_ADMIN:
            raise MfaError("Only super admin accounts use MFA")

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