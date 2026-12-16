"""Organisation lookup helpers."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.gm_credit.entity import GmCreditRedemption
from app.domain.night.entity import (
    NightOccurrence,
    NightSeries,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.organization.entity import Organization
from app.domain.organization.slugify import allocate_unique_slug
from app.domain.messaging.enums import MessageChannel
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.whatsapp_admin_service import WhatsAppAdminService
from app.services.night_table_image_service import NightTableImageService
from app.services.organization_icon_service import OrganizationIconService

ARCHIVE_RETENTION_DAYS = 90


class OrganizationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_slug(self, slug: str) -> Optional[Organization]:
        result = await self.db.execute(
            select(Organization).where(
                Organization.slug == slug, Organization.archived_at.is_(None)
            )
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

    async def get_or_404(self, organization_id: UUID) -> Organization:
        organization = await self.db.get(Organization, organization_id)
        if organization is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found",
            )
        return organization

    async def archive(self, organization: Organization) -> Organization:
        if organization.archived_at is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Organisation is already archived",
            )
        organization.archived_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(organization)
        return organization

    async def restore(self, organization: Organization) -> Organization:
        if organization.archived_at is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Organisation is not archived",
            )
        organization.archived_at = None
        await self.db.flush()
        await self.db.refresh(organization)
        return organization

    async def purge(
        self, organization: Organization, confirm_slug: str, actor: User
    ) -> None:
        """Permanently delete an organisation archived for the retention period."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=ARCHIVE_RETENTION_DAYS)
        if organization.archived_at is None or organization.archived_at > cutoff:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Organisation must be archived for "
                    f"{ARCHIVE_RETENTION_DAYS} days before permanent deletion"
                ),
            )
        if confirm_slug != organization.slug:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation does not match the organisation slug",
            )
        await self._unlink_whatsapp(organization.id, actor)
        await self._remove_uploaded_files(organization)
        # Redemptions restrict deleting their store, so they go before the cascade.
        await self.db.execute(
            delete(GmCreditRedemption).where(
                GmCreditRedemption.organization_id == organization.id
            )
        )
        await self.db.execute(
            delete(Organization).where(Organization.id == organization.id)
        )

    async def _unlink_whatsapp(self, organization_id: UUID, actor: User) -> None:
        integration = await MessagingRepository(self.db).get_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        if integration and integration.secret_encrypted:
            await WhatsAppAdminService(self.db).revoke(organization_id, actor)

    async def _remove_uploaded_files(self, organization: Organization) -> None:
        """Delete media the database cascade would leave behind."""
        if organization.icon_media_id is not None:
            await OrganizationIconService(self.db).delete_icon(organization)
        tables = await self.db.execute(
            select(NightTable)
            .outerjoin(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
            .outerjoin(NightSeries, NightOccurrence.series_id == NightSeries.id)
            .outerjoin(RoomTable, NightTable.room_table_id == RoomTable.id)
            .outerjoin(Room, RoomTable.room_id == Room.id)
            .outerjoin(Venue, Room.venue_id == Venue.id)
            .where(
                NightTable.image_media_id.is_not(None),
                or_(
                    NightSeries.organization_id == organization.id,
                    Venue.organization_id == organization.id,
                ),
            )
        )
        images = NightTableImageService(self.db)
        for table in tables.scalars().all():
            await images.purge_uploaded_cover(table)
        await self.db.flush()
