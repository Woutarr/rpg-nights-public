"""
Organization API endpoints.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_current_user_optional
from app.api.deps.permissions import assert_same_organization, require_super_admin
from app.api.v1.endpoint.admin import require_admin
from app.core.database import get_db
from app.domain.organization import Organization
from app.domain.organization.schemas import (
    JoinOrganizationResponse,
    OrganizationBySlugRead,
    HomePreviewOrgRowRead,
    OrganizationCreate,
    OrganizationMemberCreate,
    OrganizationMemberRead,
    OrganizationMemberUpdate,
    OrganizationProfileUpdate,
    OrganizationPublicRead,
    OrganizationPublicUpdate,
    OrganizationRead,
    OrganizationTimezoneUpdate,
    OrganizationUpdate,
    OrganizationWaitlistUpdate,
)
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.domain.user.entity import User
from app.services.night_service import NightService
from app.services.organization import OrganizationService
from app.services.organization_icon_service import OrganizationIconService
from app.services.admin_user_service import AdminUserService
from app.services.audit_service import AuditService
from app.services.organization_membership import OrganizationMembershipService
from app.services.password_reset_service import PasswordResetService, is_pending_invite
from app.services.organization_serialization import (
    organization_to_by_slug_read,
    organization_to_read,
)

router = APIRouter()


@router.get("/public", response_model=list[OrganizationPublicRead])
async def list_public_organizations(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
):
    """List public organisations for global sign-up (id, name, slug only)."""
    query = (
        select(Organization)
        .where(Organization.is_public.is_(True), Organization.archived_at.is_(None))
        .order_by(Organization.name)
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/home-preview", response_model=list[HomePreviewOrgRowRead])
async def home_preview(
    organization_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    viewer: Optional[User] = Depends(get_current_user_optional),
):
    """Upcoming published tables grouped by organisation for the global homepage."""
    return await NightService(db).list_home_preview(viewer, organization_id)


@router.get("/by-slug/{slug}", response_model=OrganizationBySlugRead)
async def get_organization_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db),
):
    """Resolve an organisation for org-scoped URLs and invite links."""
    organization = await OrganizationService(db).get_by_slug(slug)
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )
    return organization_to_by_slug_read(organization)


@router.post(
    "/by-slug/{slug}/join",
    response_model=JoinOrganizationResponse,
)
async def join_organization_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Join an organisation via invite link (idempotent)."""
    organization = await OrganizationService(db).get_by_slug(slug)
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )
    service = OrganizationMembershipService(db)
    membership, already_member = await service.join_as_member(
        current_user.id, organization.id
    )
    await db.commit()
    return JoinOrganizationResponse(
        organization_id=organization.id,
        membership_id=membership.id,
        role=OrganizationMembershipRole(membership.role),
        already_member=already_member,
    )


@router.get("/", response_model=list[OrganizationRead])
async def list_organizations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
    skip: int = 0,
    limit: int = 100,
    include_archived: bool = False,
):
    """List organisations (admin). Org admins see only their organisation."""
    query = select(Organization).order_by(Organization.name)
    if not (include_archived and current_user.global_role == GlobalRole.SUPER_ADMIN):
        query = query.where(Organization.archived_at.is_(None))
    if current_user.global_role != GlobalRole.SUPER_ADMIN:
        svc = OrganizationMembershipService(db)
        org_ids = await svc.admin_organization_ids(current_user)
        if not org_ids:
            return []
        query = query.where(Organization.id.in_(org_ids))
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    return [organization_to_read(o) for o in result.scalars().all()]


@router.post("/", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
async def create_organization(
    org_in: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    """Create a new organization (super admin only)."""
    existing = await db.execute(
        select(Organization).where(Organization.slug == org_in.slug)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Organization with slug '{org_in.slug}' already exists",
        )

    organization = Organization(**org_in.model_dump())
    db.add(organization)
    await db.flush()
    await db.refresh(organization)
    await AuditService(db).record_platform_action(
        actor_id=current_user.id,
        action="CREATE",
        entity_type="organization",
        entity_id=organization.id,
        new_data={"name": organization.name, "slug": organization.slug},
    )
    await db.commit()

    return organization_to_read(organization)


@router.get("/{organization_id}", response_model=OrganizationRead)
async def get_organization(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Retrieve a single organization by ID (admin or public if is_public)."""
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()

    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    if organization.archived_at is not None and (
        current_user is None or current_user.global_role != GlobalRole.SUPER_ADMIN
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    if organization.is_public:
        return organization_to_read(organization)

    if current_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    if current_user.global_role == GlobalRole.SUPER_ADMIN:
        return organization_to_read(organization)

    from app.services.organization_membership import OrganizationMembershipService

    mem_svc = OrganizationMembershipService(db)
    if await mem_svc.get_membership(current_user.id, organization_id):
        return organization_to_read(organization)

    if await mem_svc.can_manage_org(current_user, organization_id):
        return organization_to_read(organization)

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")


@router.put("/{organization_id}", response_model=OrganizationRead)
async def update_organization(
    organization_id: UUID,
    org_in: OrganizationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    """Update an existing organization (super admin only)."""
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()

    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    old_snapshot = {k: getattr(organization, k) for k in org_in.model_dump(exclude_unset=True)}
    update_data = org_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(organization, field, value)

    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization",
        entity_id=organization_id,
        old_data=old_snapshot,
        new_data=update_data,
    )
    await db.commit()
    await db.refresh(organization)

    return organization_to_read(organization)


async def _record_lifecycle_action(
    db: AsyncSession, actor: User, action: str, organization: Organization
) -> None:
    await AuditService(db).record_platform_action(
        actor_id=actor.id,
        action=action,
        entity_type="organization",
        entity_id=organization.id,
        new_data={"name": organization.name, "slug": organization.slug},
    )


@router.post("/{organization_id}/archive", response_model=OrganizationRead)
async def archive_organization(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    """Hide an organisation while keeping its data (super admin only)."""
    service = OrganizationService(db)
    organization = await service.archive(await service.get_or_404(organization_id))
    await _record_lifecycle_action(db, current_user, "ARCHIVE", organization)
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


@router.post("/{organization_id}/restore", response_model=OrganizationRead)
async def restore_organization(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    """Bring an archived organisation back (super admin only)."""
    service = OrganizationService(db)
    organization = await service.restore(await service.get_or_404(organization_id))
    await _record_lifecycle_action(db, current_user, "RESTORE", organization)
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


@router.delete("/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
async def purge_organization(
    organization_id: UUID,
    confirm_slug: str = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    """Permanently delete a long-archived organisation (super admin only)."""
    service = OrganizationService(db)
    organization = await service.get_or_404(organization_id)
    await service.purge(organization, confirm_slug, current_user)
    await _record_lifecycle_action(db, current_user, "PURGE", organization)
    await db.commit()


@router.patch("/{organization_id}/public", response_model=OrganizationRead)
async def update_organization_public_flag(
    organization_id: UUID,
    body: OrganizationPublicUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Org admin toggles public visibility for their organisation."""
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()

    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    await assert_same_organization(current_user, organization_id, db)
    old_public = organization.is_public
    organization.is_public = body.is_public
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization",
        entity_id=organization_id,
        old_data={"is_public": old_public},
        new_data={"is_public": body.is_public},
    )
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


@router.patch("/{organization_id}/timezone", response_model=OrganizationRead)
async def update_organization_timezone(
    organization_id: UUID,
    body: OrganizationTimezoneUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Org admin sets the organisation event timezone."""
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()

    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    await assert_same_organization(current_user, organization_id, db)
    old_tz = organization.timezone
    organization.timezone = body.timezone
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization",
        entity_id=organization_id,
        old_data={"timezone": old_tz},
        new_data={"timezone": body.timezone},
    )
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


@router.patch("/{organization_id}/waitlist", response_model=OrganizationRead)
async def update_organization_waitlist(
    organization_id: UUID,
    body: OrganizationWaitlistUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Org admin sets maximum waitlist spots per full table."""
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()

    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    await assert_same_organization(current_user, organization_id, db)
    old_max = organization.max_waitlist
    organization.max_waitlist = body.max_waitlist
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization",
        entity_id=organization_id,
        old_data={"max_waitlist": old_max},
        new_data={"max_waitlist": body.max_waitlist},
    )
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


@router.patch("/{organization_id}/profile", response_model=OrganizationRead)
async def update_organization_profile(
    organization_id: UUID,
    body: OrganizationProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Org admin updates display name; slug is regenerated from the name."""
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()

    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    await assert_same_organization(current_user, organization_id, db)
    old_name = organization.name
    old_slug = organization.slug
    svc = OrganizationService(db)
    await svc.set_display_name(organization, body.name)
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization",
        entity_id=organization_id,
        old_data={"name": old_name, "slug": old_slug},
        new_data={"name": organization.name, "slug": organization.slug},
    )
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


@router.post("/{organization_id}/icon", response_model=OrganizationRead)
async def upload_organization_icon(
    organization_id: UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )
    await assert_same_organization(current_user, organization_id, db)
    body = await file.read()
    svc = OrganizationIconService(db)
    organization = await svc.set_icon(
        organization,
        current_user.id,
        body,
        file.filename or "icon",
        file.content_type,
    )
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


@router.delete("/{organization_id}/icon", response_model=OrganizationRead)
async def delete_organization_icon(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )
    await assert_same_organization(current_user, organization_id, db)
    svc = OrganizationIconService(db)
    organization = await svc.delete_icon(organization)
    await db.commit()
    await db.refresh(organization)
    return organization_to_read(organization)


def _membership_service(db: AsyncSession = Depends(get_db)) -> OrganizationMembershipService:
    return OrganizationMembershipService(db)


def _member_read(
    membership, user: User, organization_id: UUID, *, invited: bool = False
) -> OrganizationMemberRead:
    return OrganizationMemberRead(
        membership_id=membership.id,
        user_id=user.id,
        organization_id=organization_id,
        email=user.email,
        full_name=user.full_name,
        role=OrganizationMembershipRole(membership.role),
        can_collect_payments=bool(membership.can_collect_payments),
        invite_pending=is_pending_invite(user),
        invited=invited,
    )


@router.get(
    "/{organization_id}/members",
    response_model=list[OrganizationMemberRead],
)
async def list_organization_members(
    organization_id: UUID,
    current_user: User = Depends(require_admin),
    service: OrganizationMembershipService = Depends(_membership_service),
):
    await service.assert_can_manage_org(current_user, organization_id)
    rows = await service.list_members(organization_id)
    return [_member_read(m, u, organization_id) for m, u in rows]


@router.post(
    "/{organization_id}/members",
    response_model=OrganizationMemberRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_organization_member(
    organization_id: UUID,
    body: OrganizationMemberCreate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: OrganizationMembershipService = Depends(_membership_service),
):
    await service.assert_can_manage_org(current_user, organization_id)

    invited = False
    if body.user_id:
        user = await db.get(User, body.user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="No account found for this user")
        membership = await service.add_member(organization_id, user, body.role)
    else:
        email = str(body.email).strip().lower()
        result = await db.execute(select(User).where(func.lower(User.email) == email))
        user = result.scalar_one_or_none()
        if user is None:
            # No account yet: invite them; they join with this role once they set a password.
            user, membership = await AdminUserService(db).invite_to_organization(
                email,
                organization_id,
                body.role,
                locale=current_user.locale or "en",
            )
            invited = True
        else:
            membership = await service.add_member(organization_id, user, body.role)
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="CREATE",
        entity_type="organization_membership",
        entity_id=membership.id,
        new_data={
            "user_id": str(user.id),
            "role": body.role.value,
            "invited": invited,
        },
    )
    await db.commit()
    return _member_read(membership, user, organization_id, invited=invited)


@router.patch(
    "/{organization_id}/members/{user_id}",
    response_model=OrganizationMemberRead,
)
async def update_organization_member(
    organization_id: UUID,
    user_id: UUID,
    body: OrganizationMemberUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: OrganizationMembershipService = Depends(_membership_service),
):
    await service.assert_can_manage_org(current_user, organization_id)

    existing = await service.get_membership(user_id, organization_id)
    old_role = existing.role if existing else None
    old_collect = existing.can_collect_payments if existing else None
    membership = await service.update_member(
        organization_id,
        user_id,
        role=body.role,
        can_collect_payments=body.can_collect_payments,
    )
    user = await db.get(User, user_id)
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="UPDATE",
        entity_type="organization_membership",
        entity_id=membership.id,
        old_data={"role": old_role, "can_collect_payments": old_collect},
        new_data={
            **({"role": body.role.value} if body.role is not None else {}),
            **(
                {"can_collect_payments": body.can_collect_payments}
                if body.can_collect_payments is not None
                else {}
            ),
        },
    )
    await db.commit()
    return _member_read(membership, user, organization_id)


@router.delete(
    "/{organization_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_organization_member(
    organization_id: UUID,
    user_id: UUID,
    current_user: User = Depends(require_admin),
    service: OrganizationMembershipService = Depends(_membership_service),
):
    await service.assert_can_manage_org(current_user, organization_id)
    await service.remove_member(organization_id, user_id)


@router.post(
    "/{organization_id}/members/{user_id}/password-reset",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def send_organization_member_password_reset(
    organization_id: UUID,
    user_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = PasswordResetService(db)
    await svc.send_admin_password_reset(
        actor=current_user,
        target_user_id=user_id,
        organization_id=organization_id,
    )
