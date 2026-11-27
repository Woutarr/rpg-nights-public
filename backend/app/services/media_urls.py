"""Build public URLs for stored media."""
from uuid import UUID


def media_content_path(media_id: UUID) -> str:
    return f"/api/v1/media/{media_id}/content"


def icon_url_for_media_id(media_id: UUID | None) -> str | None:
    if media_id is None:
        return None
    return media_content_path(media_id)