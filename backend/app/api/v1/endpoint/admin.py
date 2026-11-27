"""
Admin API endpoints.

Platform management: SUPER_ADMIN for global user ops; org staff use memberships.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domain.user.entity import User
from app.domain.user.schemas import (
    PaginatedUsersResponse,
    UserOrganizationMembershipRead,
    UserOrganizationMembershipsUpdate,
    UserRead,
    UserRoleUpdate,
    UserStatusUpdate,
)
from app.domain.shared.entity import OrganizationMembershipRole, GlobalRole
from app.api.deps.permissions import require_super_admin, require_org_platform_admin
from app.services.organization_membership import OrganizationMembershipService
from app.domain.organization.entity import OrganizationMembership
from app.api.deps.permissions import assert_same_organization
from app.services.admin_org_stats import get_organization_admin_stats

router = APIRouter()

require_admin = require_org_platform_admin


@router.get("/users", response_model=PaginatedUsersResponse)
async def list_users(
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 50,
    sort: str = "name",
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    base = select(User)
    if role:
        base = base.where(User.global_role == role)
    if is_active is not None:
        base = base.where(User.is_active == is_active)

    count_q = select(func.count(User.id))
    if role:
        count_q = count_q.where(User.global_role == role)
    if is_active is not None:
        count_q = count_q.where(User.is_active == is_active)
    total = (await db.execute(count_q)).scalar() or 0

    order = User.email.asc()
    if sort == "-name":
        order = User.full_name.desc().nullslast()
    elif sort == "name":
        order = User.full_name.asc().nullslast()
    elif sort == "-email":
        order = User.email.desc()
    elif sort == "email":
        order = User.email.asc()

    query = base.order_by(order).offset(skip).limit(limit)
    result = await db.execute(query)
    return PaginatedUsersResponse(items=result.scalars().all(), total=total)


@router.get("/users/{user_id}", response_model=UserRead)
async def get_user(
    user_id: UUID,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/users/{user_id}/role", response_model=UserRead)
async def update_user_role(
    user_id: UUID,
    role_update: UserRoleUpdate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    if role_update.global_role not in (GlobalRole.SUPER_ADMIN, GlobalRole.USER):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="global_role must be SUPER_ADMIN or USER",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.id == current_user.id and role_update.global_role == GlobalRole.USER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot demote yourself",
        )

    user.global_role = role_update.global_role
    if role_update.global_role == GlobalRole.USER:
        user.organization_id = None
    await db.flush()
    await db.refresh(user)
    return user


@router.get(
    "/users/{user_id}/organization-memberships",
    response_model=List[UserOrganizationMembershipRead],
)
async def get_user_organization_memberships(
    user_id: UUID,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="User not found")
    svc = OrganizationMembershipService(db)
    rows = await svc.list_for_user(user_id)
    return [
        UserOrganizationMembershipRead(
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=OrganizationMembershipRole(m.role),
        )
        for m, org in rows
    ]


@router.put(
    "/users/{user_id}/organization-memberships",
    response_model=List[UserOrganizationMembershipRead],
)
async def set_user_organization_memberships(
    user_id: UUID,
    body: UserOrganizationMembershipsUpdate,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="User not found")
    svc = OrganizationMembershipService(db)
    items = [(m.organization_id, m.role) for m in body.memberships]
    await svc.sync_user_memberships(user_id, items)
    rows = await svc.list_for_user(user_id)
    return [
        UserOrganizationMembershipRead(
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=OrganizationMembershipRole(m.role),
        )
        for m, org in rows
    ]


@router.patch("/users/{user_id}/status", response_model=UserRead)
async def update_user_status(
    user_id: UUID,
    status_update: UserStatusUpdate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.id == current_user.id and not status_update.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate yourself",
        )

    if user.global_role == GlobalRole.SUPER_ADMIN and not status_update.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot deactivate SUPER_ADMIN",
        )

    user.is_active = status_update.is_active
    await db.flush()
    await db.refresh(user)
    return user


@router.get("/organizations/{organization_id}/stats")
async def get_organization_stats(
    organization_id: UUID,
    current_user: User = Depends(require_org_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    await assert_same_organization(current_user, organization_id, db)
    return await get_organization_admin_stats(db, organization_id)


@router.get("/stats")
async def get_platform_stats(
    current_user: User = Depends(require_org_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    org_scope_ids: Optional[set[UUID]] = None
    if current_user.global_role != GlobalRole.SUPER_ADMIN:
        mem_svc = OrganizationMembershipService(db)
        org_scope_ids = await mem_svc.admin_organization_ids(current_user)
        if not org_scope_ids:
            return {"users": {"total": 0, "by_role": {}}}

    users_query = select(User.global_role, func.count(User.id)).group_by(User.global_role)
    if org_scope_ids is not None:
        users_query = (
            users_query.join(
                OrganizationMembership,
                OrganizationMembership.user_id == User.id,
            )
            .where(OrganizationMembership.organization_id.in_(org_scope_ids))
            .distinct()
        )
    users_by_role = await db.execute(users_query)
    user_counts = {str(row[0]): row[1] for row in users_by_role.fetchall()}

    return {
        "users": {
            "total": sum(user_counts.values()),
            "by_role": user_counts,
        },
    }