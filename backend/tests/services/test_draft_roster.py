import pytest
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from app.services.night.draft_roster import (
    assert_user_may_host_sessions,
    assert_user_may_join_sessions,
)


def test_super_admin_cannot_host_or_join():
    user = User(
        id=uuid4(),
        email="a@test.dev",
        hashed_password="x",
        global_role=GlobalRole.SUPER_ADMIN.value,
        is_active=True,
        email_verified=True,
    )
    with pytest.raises(HTTPException) as exc:
        assert_user_may_host_sessions(user)
    assert exc.value.status_code == 403
    with pytest.raises(HTTPException) as exc2:
        assert_user_may_join_sessions(user)
    assert exc2.value.status_code == 403