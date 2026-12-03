"""Organisation lookup helpers."""
from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from uuid import UUID

from app.domain.organization.entity import Organization
from app.domain.organization.slugify import allocate_unique_slug


class OrganizationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_slug(self, slug: str) -> Optional[Organization]:
        result = await self.db.execute(
            select(Organization).where(Organization.slug == slug)
        )
        return result.scalar_one_or_none()

    async def set_display_name(
        self, organization: Organization, name: str
    ) -> Organization:
        """Update name and regenerate slug when the display name changes."""
        new_name = name.strip()
        if new_name == organization.name:
            return organization
        organization.name = new_name
        organization.slug = await allocate_unique_slug(
            self.db,
            organization.name,
            exclude_organization_id=organization.id,
        )
        return organization