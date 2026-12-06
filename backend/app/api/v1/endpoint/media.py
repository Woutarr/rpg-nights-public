"""Public media delivery."""
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.services.media_public import get_public_media

router = APIRouter()


def _resolve_public_media_path(media) -> Path:
    path = Path(settings.MEDIA_ROOT) / media.storage_key
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file missing")
    return path


@router.get("/{media_id}/content")
async def get_media_content(
    media_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Serve public org icons and game system images (cacheable)."""
    media = await get_public_media(db, media_id)
    path = _resolve_public_media_path(media)
    return FileResponse(
        path,
        media_type=media.mime_type,
        filename=media.file_name,
        content_disposition_type="inline",
        headers={"Cache-Control": "public, max-age=86400"},
    )