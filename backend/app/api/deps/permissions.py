"""
Permission dependencies.

Org-scoped and platform role checks.
"""
from typing import Callable, List
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_token_payload
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from app.api.deps.auth import get_current_active_user

_super_admin_bearer = HTTPBearer(auto_error=False)


async def assert_same_organization(
    user: User, organization_id: UUID, db: AsyncSession
) -> None:
    """SUPER_ADMIN or org ADMIN membership on this organisation."""
    if user.global_role == GlobalRole.SUPER_ADMIN:
        return
    from app.services.organization_membership import OrganizationMembershipService

    svc = OrganizationMembershipService(db)
    if await svc.can_manage_org(user, organization_id):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission for this organization",
    )


def require_super_admin(
    current_user: User = Depends(get_current_active_user),
    credentials: HTTPAuthorizationCredentials | None = Depends(_super_admin_bearer),
) -> User:
    """Dependency that requires SUPER_ADMIN role."""
    if current_user.global_role != GlobalRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin access required",
        )
    if settings.superadmin_mfa_enforced() and credentials is not None:
        payload = decode_token_payload(credentials.credentials)
        if not payload or not payload.get("mfa"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Super admin MFA verification required",
            )
    return current_user


async def require_org_platform_admin(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """SUPER_ADMIN or org ADMIN membership on at least one organisation."""
    if current_user.global_role == GlobalRole.SUPER_ADMIN:
        return current_user
    from app.services.organization_membership import OrganizationMembershipService

    svc = OrganizationMembershipService(db)
    if await svc.has_any_org_admin(current_user):
        return current_user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Admin access required",
    )


def require_roles(allowed_roles: List[GlobalRole]) -> Callable:
    """Dependency factory that checks global roles."""

    async def check_roles(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        if current_user.global_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {[r.value for r in allowed_roles]}",
            )
        return current_user

    return check_roles