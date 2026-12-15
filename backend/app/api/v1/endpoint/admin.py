"""
Admin API endpoints.

Platform management: SUPER_ADMIN for global user ops; org staff use memberships.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domain.user.entity import User
from app.domain.user.schemas import (
    AdminUserInviteCreate,
    AdminUserRead,
    SuperAdminCreate,
    PaginatedAdminUsersResponse,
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
from app.services.admin_exports import (
    admin_users_csv_bytes,
    audit_logs_csv_bytes,
    email_logs_csv_bytes,
)
from app.services.admin_org_stats import get_organization_admin_stats
from app.services.admin_user_service import AdminUserService
from app.services.password_reset_service import PasswordResetService
from app.services.audit_service import AuditService
from app.services.superadmin_mfa_service import MfaError, SuperadminMfaService
from app.domain.media.audit_schemas import AuditLogRead, PaginatedAuditLogsResponse
from app.domain.media.email_log_schemas import EmailLogRead, PaginatedEmailLogsResponse
from app.services.email_log_service import EmailLogService

router = APIRouter()

require_admin = require_org_platform_admin


@router.get(
    "/users",
    response_model=PaginatedAdminUsersResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_users(
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    q: Optional[str] = None,
    organization_id: Optional[UUID] = None,
    skip: int = 0,
    limit: int = 50,
    sort: str = "name",
    format: Optional[str] = Query(None),
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else limit
    svc = AdminUserService(db)
    items, total = await svc.list_users(
        role=role,
        is_active=is_active,
        q=q,
        organization_id=organization_id,
        skip=effective_skip,
        limit=effective_limit,
        sort=sort,
    )
    if csv_export:
        body = admin_users_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="users.csv"'},
        )
    return PaginatedAdminUsersResponse(items=items, total=total)


@router.post("/users", response_model=AdminUserRead, status_code=status.HTTP_201_CREATED)
async def create_user_invite(
    body: AdminUserInviteCreate,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = AdminUserService(db)
    return await svc.create_invited_user(body)


@router.post(
    "/super-admins",
    response_model=AdminUserRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_super_admin(
    body: SuperAdminCreate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    """Create another SUPER_ADMIN with an initial password (SUPER_ADMIN only)."""
    svc = AdminUserService(db)
    return await svc.create_super_admin(body, actor=current_user)


@router.post("/users/{user_id}/resend-invite", status_code=status.HTTP_204_NO_CONTENT)
async def resend_user_invite(
    user_id: UUID,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = AdminUserService(db)
    await svc.resend_invite(user_id)


@router.post("/users/{user_id}/password-reset", status_code=status.HTTP_204_NO_CONTENT)
async def send_user_password_reset(
    user_id: UUID,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = PasswordResetService(db)
    await svc.send_admin_password_reset(actor=current_user, target_user_id=user_id)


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

    old_role = user.global_role
    user.global_role = role_update.global_role
    if role_update.global_role == GlobalRole.USER:
        user.organization_id = None
    await AuditService(db).record_platform_action(
        actor_id=current_user.id,
        action="UPDATE",
        entity_type="user",
        entity_id=user.id,
        old_data={"global_role": str(old_role)},
        new_data={"global_role": str(role_update.global_role)},
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/users/{user_id}/reset-mfa", status_code=status.HTTP_204_NO_CONTENT)
async def reset_user_mfa(
    user_id: UUID,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    svc = SuperadminMfaService(db)
    try:
        await svc.reset_totp_for_user(actor=current_user, target=target)
        await db.commit()
    except MfaError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)


@router.get(
    "/audit/organization/{organization_id}",
    response_model=PaginatedAuditLogsResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_organization_audit_logs(
    organization_id: UUID,
    q: Optional[str] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    sort: str = Query("-created_at"),
    skip: int = 0,
    limit: int = 50,
    format: Optional[str] = Query(None),
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else limit
    svc = AuditService(db)
    rows, total = await svc.list_for_organization(
        organization_id,
        q=q,
        action=action,
        entity_type=entity_type,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        skip=effective_skip,
        limit=effective_limit,
    )
    items = [AuditLogRead.model_validate(r) for r in rows]
    if csv_export:
        body = audit_logs_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="org-activity.csv"',
            },
        )
    return PaginatedAuditLogsResponse(items=items, total=total)


@router.get(
    "/audit/platform",
    response_model=PaginatedAuditLogsResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_platform_audit_logs(
    q: Optional[str] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    sort: str = Query("-created_at"),
    skip: int = 0,
    limit: int = 50,
    format: Optional[str] = Query(None),
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else limit
    svc = AuditService(db)
    rows, total = await svc.list_platform(
        q=q,
        action=action,
        entity_type=entity_type,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        skip=effective_skip,
        limit=effective_limit,
    )
    items = [AuditLogRead.model_validate(r) for r in rows]
    if csv_export:
        body = audit_logs_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="platform-activity.csv"',
            },
        )
    return PaginatedAuditLogsResponse(items=items, total=total)


@router.get(
    "/email-logs",
    response_model=PaginatedEmailLogsResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_email_logs(
    q: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    sort: str = Query("-created_at"),
    skip: int = 0,
    limit: int = 50,
    format: Optional[str] = Query(None),
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else limit
    svc = EmailLogService(db)
    rows, total = await svc.list(
        q=q,
        status=status,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        skip=effective_skip,
        limit=effective_limit,
    )
    items = [EmailLogRead.model_validate(r) for r in rows]
    if csv_export:
        body = email_logs_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="email-log.csv"',
            },
        )
    return PaginatedEmailLogsResponse(items=items, total=total)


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
            can_collect_payments=bool(m.can_collect_payments),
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
    items = [
        (m.organization_id, m.role, m.can_collect_payments)
        for m in body.memberships
    ]
    await svc.sync_user_memberships(user_id, items)
    rows = await svc.list_for_user(user_id)
    return [
        UserOrganizationMembershipRead(
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=OrganizationMembershipRole(m.role),
            can_collect_payments=bool(m.can_collect_payments),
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