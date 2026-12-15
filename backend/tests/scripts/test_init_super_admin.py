"""Tests for the production super admin bootstrap script."""
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.security import get_password_hash, verify_password
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from scripts.init_super_admin import BootstrapError, create_super_admin, mask_email


async def test_creates_verified_super_admin(db_session):
    user = await create_super_admin(db_session, "  Owner@Example.org ", "longpassword", "Owner")

    assert user is not None
    stored = (await db_session.execute(select(User).where(User.id == user.id))).scalar_one()
    assert stored.email == "owner@example.org"
    assert stored.global_role == GlobalRole.SUPER_ADMIN
    assert stored.is_active and stored.email_verified
    assert stored.privacy_accepted_at is not None
    assert stored.privacy_accepted_at.tzinfo is not None
    assert stored.full_name == "Owner"
    assert stored.hashed_password != "longpassword"
    assert verify_password("longpassword", stored.hashed_password)


async def test_noop_when_super_admin_exists(db_session):
    first = await create_super_admin(db_session, "first@example.org", "longpassword")
    second = await create_super_admin(db_session, "second@example.org", "longpassword")

    assert first is not None
    assert second is None
    count = (
        await db_session.execute(select(User).where(User.global_role == GlobalRole.SUPER_ADMIN))
    ).scalars().all()
    assert len(count) == 1


async def test_fails_when_email_taken(db_session):
    db_session.add(
        User(
            id=uuid4(),
            email="taken@example.org",
            hashed_password=get_password_hash("whatever123"),
            full_name="Existing",
            global_role=GlobalRole.USER,
        )
    )
    await db_session.commit()

    with pytest.raises(BootstrapError, match="already in use"):
        await create_super_admin(db_session, "taken@example.org", "longpassword")


@pytest.mark.parametrize(
    ("email", "password"),
    [(None, "longpassword"), ("", "longpassword"), ("no-at-sign", "longpassword"),
     ("a@example.org", None), ("a@example.org", "short")],
)
async def test_rejects_invalid_input(db_session, email, password):
    with pytest.raises(BootstrapError):
        await create_super_admin(db_session, email, password)


def test_mask_email_hides_local_part():
    assert mask_email("someone@example.org") == "s***@example.org"
