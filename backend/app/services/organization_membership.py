"""Organisation membership queries and mutations."""
from __future__ import annotations

from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import (
    GlobalRole,
    OrganizationMembershipRole,
)
from app.domain.user.entity import User


HOST_ROLES = frozenset(
    {
        OrganizationMembershipRole.ADMIN.value,
        OrganizationMembershipRole.GM.value,
    }
)


class OrganizationMembershipService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_membership(
        self, user_id: UUID, organization_id: UUID
    ) -> Optional[OrganizationMembership]:
        result = await self.db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.organization_id == organization_id,
            )
        )
        return result.scalar_one_or_none()

    async def user_org_ids(
        self,
        user_id: UUID,
        roles: Optional[set[str]] = None,
    ) -> set[UUID]:
        query = (
            select(OrganizationMembership.organization_id)
            .join(
                Organization,
                Organization.id == OrganizationMembership.organization_id,
            )
            .where(
                OrganizationMembership.user_id == user_id,
                Organization.archived_at.is_(None),
            )
        )
        if roles is not None:
            query = query.where(OrganizationMembership.role.in_(roles))
        result = await self.db.execute(query)
        return set(result.scalars().all())

    async def is_archived(self, organization_id: UUID) -> bool:
        organization = await self.db.get(Organization, organization_id)
        return organization is not None and organization.archived_at is not None

    async def can_view_org_nights(
        self, user: Optional[User], organization: Organization
    ) -> bool:
        if user is None or organization.archived_at is not None:
            return False
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return True
        membership = await self.get_membership(user.id, organization.id)
        return membership is not None

    async def can_host_night_for_org(self, user: User, organization_id: UUID) -> bool:
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return False
        if await self.is_archived(organization_id):
            return False
        membership = await self.get_membership(user.id, organization_id)
        return membership is not None and membership.role in HOST_ROLES

    async def can_manage_org(self, user: User, organization_id: UUID) -> bool:
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return True
        if await self.is_archived(organization_id):
            return False
        membership = await self.get_membership(user.id, organization_id)
        return (
            membership is not None
            and membership.role == OrganizationMembershipRole.ADMIN.value
        )

    async def admin_organization_ids(self, user: User) -> set[UUID]:
        if user.global_role == GlobalRole.SUPER_ADMIN:
            result = await self.db.execute(
                select(Organization.id).where(Organization.archived_at.is_(None))
            )
            return set(result.scalars().all())
        return await self.user_org_ids(
            user.id, {OrganizationMembershipRole.ADMIN.value}
        )

    async def has_any_org_admin(self, user: User) -> bool:
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return True
        return bool(
            await self.user_org_ids(
                user.id, {OrganizationMembershipRole.ADMIN.value}
            )
        )

    @staticmethod
    def effective_can_collect_payments(membership: OrganizationMembership) -> bool:
        if membership.role == OrganizationMembershipRole.ADMIN.value:
            return True
        return bool(membership.can_collect_payments)

    async def can_collect_payments_for_org(
        self, user: User, organization_id: UUID
    ) -> bool:
        if await self.is_archived(organization_id):
            return False
        if user.global_role == GlobalRole.SUPER_ADMIN:
            return True
        membership = await self.get_membership(user.id, organization_id)
        if membership is None:
            return False
        return self.effective_can_collect_payments(membership)

    async def assert_can_collect_payments_for_org(
        self, user: User, organization_id: UUID
    ) -> None:
        if not await self.can_collect_payments_for_org(user, organization_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not allowed to collect payments for this organisation",
            )

    async def can_host_for_org(self, user: User, organization_id: UUID) -> bool:
        return await self.can_host_night_for_org(user, organization_id)

    async def assert_can_manage_org(self, user: User, organization_id: UUID) -> None:
        if not await self.can_manage_org(user, organization_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission for this organization",
            )

    async def assert_can_host_night_for_org(
        self, user: User, organization_id: UUID
    ) -> None:
        if not await self.can_host_night_for_org(user, organization_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not allowed to host tables for this organisation",
            )

    async def list_members(
        self, organization_id: UUID
    ) -> list[tuple[OrganizationMembership, User]]:
        result = await self.db.execute(
            select(OrganizationMembership, User)
            .join(User, OrganizationMembership.user_id == User.id)
            .where(OrganizationMembership.organization_id == organization_id)
            .order_by(User.full_name, User.email)
        )
        return list(result.all())

    async def join_as_member(
        self, user_id: UUID, organization_id: UUID
    ) -> tuple[OrganizationMembership, bool]:
        """
        Add MEMBER membership without committing.

        Returns (membership, already_member).
        """
        existing = await self.get_membership(user_id, organization_id)
        if existing:
            return existing, True
        membership = OrganizationMembership(
            user_id=user_id,
            organization_id=organization_id,
            role=OrganizationMembershipRole.MEMBER.value,
        )
        self.db.add(membership)
        await self.db.flush()
        await self.db.refresh(membership)
        return membership, False

    async def add_member(
        self,
        organization_id: UUID,
        user: User,
        role: OrganizationMembershipRole,
    ) -> OrganizationMembership:
        existing = await self.get_membership(user.id, organization_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already a member of this organisation",
            )
        membership = OrganizationMembership(
            user_id=user.id,
            organization_id=organization_id,
            role=role.value,
        )
        self.db.add(membership)
        await self.db.commit()
        await self.db.refresh(membership)
        return membership

    async def update_member_role(
        self,
        organization_id: UUID,
        user_id: UUID,
        role: OrganizationMembershipRole,
    ) -> OrganizationMembership:
        membership = await self.get_membership(user_id, organization_id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership not found",
            )
        membership.role = role.value
        await self.db.commit()
        await self.db.refresh(membership)
        return membership

    async def update_member(
        self,
        organization_id: UUID,
        user_id: UUID,
        *,
        role: Optional[OrganizationMembershipRole] = None,
        can_collect_payments: Optional[bool] = None,
    ) -> OrganizationMembership:
        membership = await self.get_membership(user_id, organization_id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership not found",
            )
        if role is not None:
            membership.role = role.value
        if can_collect_payments is not None:
            if membership.role == OrganizationMembershipRole.ADMIN.value:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Organisation admins always collect payments",
                )
            membership.can_collect_payments = can_collect_payments
        await self.db.commit()
        await self.db.refresh(membership)
        return membership

    async def remove_member(self, organization_id: UUID, user_id: UUID) -> None:
        result = await self.db.execute(
            delete(OrganizationMembership).where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == user_id,
            )
        )
        if result.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership not found",
            )
        await self.db.commit()

    async def list_for_user(
        self, user_id: UUID
    ) -> list[tuple[OrganizationMembership, Organization]]:
        result = await self.db.execute(
            select(OrganizationMembership, Organization)
            .join(
                Organization,
                Organization.id == OrganizationMembership.organization_id,
            )
            .where(
                OrganizationMembership.user_id == user_id,
                Organization.archived_at.is_(None),
            )
            .order_by(Organization.name)
        )
        return list(result.all())

    async def upsert_membership(
        self,
        user_id: UUID,
        organization_id: UUID,
        role: OrganizationMembershipRole,
        can_collect_payments: Optional[bool] = None,
    ) -> OrganizationMembership:
        existing = await self.get_membership(user_id, organization_id)
        if existing:
            existing.role = role.value
            if can_collect_payments is not None:
                if role == OrganizationMembershipRole.ADMIN:
                    existing.can_collect_payments = False
                else:
                    existing.can_collect_payments = can_collect_payments
            return existing
        membership = OrganizationMembership(
            user_id=user_id,
            organization_id=organization_id,
            role=role.value,
            can_collect_payments=(
                False
                if role == OrganizationMembershipRole.ADMIN
                else bool(can_collect_payments)
            ),
        )
        self.db.add(membership)
        return membership

    async def sync_user_memberships(
        self,
        user_id: UUID,
        items: Sequence[tuple[UUID, OrganizationMembershipRole, Optional[bool]]],
    ) -> list[OrganizationMembership]:
        if not items:
            org_ids: set[UUID] = set()
        else:
            org_ids = {item[0] for item in items}
            result = await self.db.execute(
                select(Organization.id).where(Organization.id.in_(org_ids))
            )
            found = set(result.scalars().all())
            missing = org_ids - found
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Organization not found",
                )

        seen: set[UUID] = set()
        for organization_id, role, can_collect_payments in items:
            if organization_id in seen:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Duplicate organisation in membership list",
                )
            seen.add(organization_id)
            await self.upsert_membership(
                user_id,
                organization_id,
                role,
                can_collect_payments=can_collect_payments,
            )

        existing = await self.db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user_id
            )
        )
        for membership in existing.scalars().all():
            if membership.organization_id not in org_ids:
                await self.db.delete(membership)

        await self.db.commit()
        refreshed = await self.list_for_user(user_id)
        return [m for m, _ in refreshed]

    async def upsert_admin_membership(
        self, user_id: UUID, organization_id: UUID
    ) -> OrganizationMembership:
        membership = await self.upsert_membership(
            user_id, organization_id, OrganizationMembershipRole.ADMIN
        )
        await self.db.commit()
        await self.db.refresh(membership)
        return membership

    async def upsert_admin_memberships(
        self, user_id: UUID, organization_ids: Sequence[UUID]
    ) -> None:
        for organization_id in organization_ids:
            await self.upsert_membership(
                user_id, organization_id, OrganizationMembershipRole.ADMIN
            )
        await self.db.commit()
