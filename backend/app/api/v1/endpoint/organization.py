"""
Organization API endpoints.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_current_user_optional
from app.api.deps.permissions import assert_same_organization, require_super_admin
from app.api.v1.endpoint.admin import require_admin
from app.core.database import get_db
from app.domain.organization import Organization
from app.domain.organization.schemas import (
    JoinOrganizationResponse,
    OrganizationBySlugRead,
    OrganizationCreate,
    OrganizationMemberCreate,
    OrganizationMemberRead,
    OrganizationMemberRoleUpdate,
    OrganizationPublicRead,
    OrganizationPublicUpdate,
    OrganizationRead,
    OrganizationTimezoneUpdate,
    OrganizationUpdate,
)
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.domain.user.entity import User
from app.services.organization import OrganizationService
from app.services.organization_icon_service import OrganizationIconService
from app.services.organization_membership import OrganizationMembershipService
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
    """List organisations visible on the public site (id, name, slug only)."""
    query = (
        select(Organization)
        .where(Organization.is_public.is_(True))
        .order_by(Organization.name)
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(query)
    return result.scalars().all()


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
):
    """List organisations (admin). Org admins see only their organisation."""
    query = select(Organization).order_by(Organization.name)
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
    _: User = Depends(require_super_admin),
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
    _: User = Depends(require_super_admin),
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

    update_data = org_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(organization, field, value)

    await db.flush()
    await db.refresh(organization)

    return organization_to_read(organization)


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
    organization.is_public = body.is_public
    await db.flush()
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
    organization.timezone = body.timezone
    await db.flush()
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


@router.delete("/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_organization(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_super_admin),
):
    """Delete an organization (super admin only)."""
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    organization = result.scalar_one_or_none()

    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    await db.delete(organization)


def _membership_service(db: AsyncSession = Depends(get_db)) -> OrganizationMembershipService:
    return OrganizationMembershipService(db)


def _member_read(
    membership, user: User, organization_id: UUID
) -> OrganizationMemberRead:
    return OrganizationMemberRead(
        membership_id=membership.id,
        user_id=user.id,
        organization_id=organization_id,
        email=user.email,
        full_name=user.full_name,
        role=OrganizationMembershipRole(membership.role),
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
    is_super = current_user.global_role == GlobalRole.SUPER_ADMIN
    if body.role == OrganizationMembershipRole.ADMIN and not is_super:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only SUPER_ADMIN can assign organisation ADMIN",
        )
    if not is_super and body.role not in (
        OrganizationMembershipRole.GM,
        OrganizationMembershipRole.MEMBER,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Org admins may assign GM or MEMBER only",
        )

    if body.user_id:
        user = await db.get(User, body.user_id)
    else:
        result = await db.execute(select(User).where(User.email == body.email))
        user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    membership = await service.add_member(organization_id, user, body.role)
    return _member_read(membership, user, organization_id)


@router.patch(
    "/{organization_id}/members/{user_id}",
    response_model=OrganizationMemberRead,
)
async def update_organization_member(
    organization_id: UUID,
    user_id: UUID,
    body: OrganizationMemberRoleUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: OrganizationMembershipService = Depends(_membership_service),
):
    await service.assert_can_manage_org(current_user, organization_id)
    is_super = current_user.global_role == GlobalRole.SUPER_ADMIN
    if body.role == OrganizationMembershipRole.ADMIN and not is_super:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only SUPER_ADMIN can assign organisation ADMIN",
        )
    if not is_super and body.role not in (
        OrganizationMembershipRole.GM,
        OrganizationMembershipRole.MEMBER,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Org admins may assign GM or MEMBER only",
        )

    membership = await service.update_member_role(
        organization_id, user_id, body.role
    )
    user = await db.get(User, user_id)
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
