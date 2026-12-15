#!/usr/bin/env python3
"""
Create the first Super Admin account on an empty (production) database.

Usage (inside the sl-api container):
    python -m scripts.init_super_admin

Environment variables:
    SUPER_ADMIN_EMAIL     Email for the super admin (required)
    SUPER_ADMIN_PASSWORD  Password, at least 8 characters (required)
    SUPER_ADMIN_NAME      Display name (optional, default "Super Admin")

The values are never stored in the repository: pass them on the command line
or through the server's .env file (gitignored).
"""
import asyncio
import os
import sys
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.domain.shared.entity import GlobalRole  # noqa: E402
from app.domain.user.entity import User  # noqa: E402

MIN_PASSWORD_LENGTH = 8


class BootstrapError(Exception):
    """Raised when the super admin cannot be created."""


def mask_email(email: str) -> str:
    """Return the email with the local part hidden, e.g. j***@example.org."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


def validate_input(email: str | None, password: str | None) -> tuple[str, str]:
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise BootstrapError("SUPER_ADMIN_EMAIL is required and must be a valid email")
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise BootstrapError(
            f"SUPER_ADMIN_PASSWORD is required (at least {MIN_PASSWORD_LENGTH} characters)"
        )
    return email, password


async def create_super_admin(
    session: AsyncSession,
    email: str | None,
    password: str | None,
    full_name: str = "Super Admin",
) -> User | None:
    """Create the super admin. Returns None if one already exists."""
    email, password = validate_input(email, password)

    existing = await session.execute(
        select(User).where(User.global_role == GlobalRole.SUPER_ADMIN).limit(1)
    )
    if existing.scalar_one_or_none():
        return None

    taken = await session.execute(select(User).where(User.email == email))
    if taken.scalar_one_or_none():
        raise BootstrapError(f"Email {mask_email(email)} is already in use")

    user = User(
        id=uuid4(),
        email=email,
        hashed_password=get_password_hash(password),
        full_name=full_name,
        global_role=GlobalRole.SUPER_ADMIN,
        is_active=True,
        email_verified=True,
        privacy_accepted_at=datetime.now(timezone.utc),
    )
    session.add(user)
    await session.commit()
    return user


async def run(email: str | None, password: str | None, full_name: str) -> int:
    engine = create_async_engine(settings.DATABASE_URL)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as session:
            user = await create_super_admin(session, email, password, full_name)
    except BootstrapError as exc:
        print(f"Error: {exc}")
        return 1
    finally:
        await engine.dispose()

    if user is None:
        print("A Super Admin already exists. Nothing to do.")
    else:
        print(f"Super Admin created: {mask_email(user.email)} (id {user.id})")
    return 0


def main() -> None:
    sys.exit(
        asyncio.run(
            run(
                os.environ.get("SUPER_ADMIN_EMAIL"),
                os.environ.get("SUPER_ADMIN_PASSWORD"),
                os.environ.get("SUPER_ADMIN_NAME") or "Super Admin",
            )
        )
    )


if __name__ == "__main__":
    main()
