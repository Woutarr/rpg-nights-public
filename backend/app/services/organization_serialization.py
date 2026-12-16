"""Map organisation entities to API read models."""
from datetime import timedelta

from app.domain.organization.entity import Organization
from app.domain.organization.schemas import OrganizationBySlugRead, OrganizationRead
from app.services.media_urls import icon_url_for_media_id
from app.services.organization import ARCHIVE_RETENTION_DAYS


def organization_to_read(organization: Organization) -> OrganizationRead:
    base = OrganizationRead.model_validate(organization)
    purge_available_at = None
    if organization.archived_at is not None:
        purge_available_at = organization.archived_at + timedelta(
            days=ARCHIVE_RETENTION_DAYS
        )
    return base.model_copy(
        update={
            "icon_url": icon_url_for_media_id(organization.icon_media_id),
            "purge_available_at": purge_available_at,
        }
    )


def organization_to_by_slug_read(organization: Organization) -> OrganizationBySlugRead:
    base = OrganizationBySlugRead.model_validate(organization)
    return base.model_copy(
        update={"icon_url": icon_url_for_media_id(organization.icon_media_id)}
    )