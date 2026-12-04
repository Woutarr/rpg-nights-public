"""
Security utilities.

Password hashing and JWT token management.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import jwt, JWTError
from passlib.context import CryptContext

from app.core.config import settings

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password for storing."""
    return pwd_context.hash(password)


def create_access_token(
    subject: str,
    expires_delta: Optional[timedelta] = None,
    *,
    mfa_verified: bool = False,
) -> str:
    """
    Create a JWT access token.

    Args:
        subject: The subject of the token (typically user ID)
        expires_delta: Optional custom expiration time
    """
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    if mfa_verified:
        to_encode["mfa"] = True

    return jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


MFA_PENDING_TOKEN_TYPE = "mfa_pending"


def decode_token_payload(token: str) -> Optional[dict[str, Any]]:
    """Decode JWT and return the payload dict, or None if invalid."""
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except JWTError:
        return None


def decode_access_token(token: str) -> Optional[str]:
    """
    Decode and validate a JWT access token.

    Returns the subject (user ID) if valid, None otherwise.
    """
    payload = decode_token_payload(token)
    if not payload:
        return None
    if payload.get("typ") == MFA_PENDING_TOKEN_TYPE:
        return None
    return payload.get("sub")


def create_mfa_pending_token(
    subject: str,
    expires_minutes: int = 10,
    *,
    remember_me: bool = False,
) -> str:
    """Short-lived token issued after password login before TOTP verification."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    to_encode: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "typ": MFA_PENDING_TOKEN_TYPE,
    }
    if remember_me:
        to_encode["remember"] = True
    return jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_mfa_pending_payload(token: str) -> Optional[dict[str, Any]]:
    """Return MFA pending JWT payload, or None."""
    payload = decode_token_payload(token)
    if not payload or payload.get("typ") != MFA_PENDING_TOKEN_TYPE:
        return None
    return payload


def decode_mfa_pending_token(token: str) -> Optional[str]:
    """Return user id from an MFA pending token, or None."""
    payload = decode_mfa_pending_payload(token)
    if not payload:
        return None
    return payload.get("sub")


def mfa_pending_remember_me(token: str) -> bool:
    """Whether the login that created this pending token used remember-me."""
    payload = decode_mfa_pending_payload(token)
    return bool(payload and payload.get("remember"))