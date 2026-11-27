"""Map organisation entities to API read models."""
from app.domain.organization.entity import Organization
from app.domain.organization.schemas import OrganizationBySlugRead, OrganizationRead
from app.services.media_urls import icon_url_for_media_id


def organization_to_read(organization: Organization) -> OrganizationRead:
    base = OrganizationRead.model_validate(organization)
    return base.model_copy(
        update={"icon_url": icon_url_for_media_id(organization.icon_media_id)}
    )


def organization_to_by_slug_read(organization: Organization) -> OrganizationBySlugRead:
    base = OrganizationBySlugRead.model_validate(organization)
    return base.model_copy(
        update={"icon_url": icon_url_for_media_id(organization.icon_media_id)}
    )