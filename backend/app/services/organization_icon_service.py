"""Upload and remove organisation header icons."""
from __future__ import annotations

import mimetypes
import uuid
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.media.entity import Media
from app.domain.organization.entity import Organization

ORG_ICON_PURPOSE = "ORG_ICON"
ORG_ICON_ENTITY_TYPE = "ORGANIZATION"

ALLOWED_ICON_MIMES = frozenset({"image/png", "image/jpeg", "image/webp"})


def _extension_for_mime(mime_type: str) -> str:
    ext = mimetypes.guess_extension(mime_type, strict=False) or ""
    if mime_type == "image/jpeg" and ext in (".jpe", ".jpeg"):
        return ".jpg"
    if ext == ".jpe":
        return ".jpg"
    return ext or ".bin"


class OrganizationIconService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._root = Path(settings.MEDIA_ROOT)

    def _validate_upload(self, content_type: str | None, size: int) -> str:
        if not content_type or content_type not in ALLOWED_ICON_MIMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Icon must be PNG, JPEG, or WebP",
            )
        if size <= 0 or size > settings.MEDIA_MAX_ICON_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Icon must be at most {settings.MEDIA_MAX_ICON_BYTES} bytes",
            )
        return content_type

    async def set_icon(
        self,
        organization: Organization,
        uploaded_by_user_id: UUID,
        file_bytes: bytes,
        file_name: str,
        content_type: str | None,
    ) -> Organization:
        mime = self._validate_upload(content_type, len(file_bytes))
        await self._remove_icon_media(organization, delete_files=True)

        media_id = uuid.uuid4()
        ext = _extension_for_mime(mime)
        rel_path = Path("orgs") / str(organization.id) / f"{media_id}{ext}"
        abs_path = self._root / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_bytes(file_bytes)

        media = Media(
            id=media_id,
            uploaded_by_user_id=uploaded_by_user_id,
            entity_type=ORG_ICON_ENTITY_TYPE,
            entity_id=organization.id,
            storage_key=str(rel_path),
            file_name=file_name or f"icon{ext}",
            mime_type=mime,
            file_size=len(file_bytes),
            purpose=ORG_ICON_PURPOSE,
        )
        self._db.add(media)
        organization.icon_media_id = media_id
        await self._db.flush()
        await self._db.refresh(organization)
        return organization

    async def delete_icon(self, organization: Organization) -> Organization:
        await self._remove_icon_media(organization, delete_files=True)
        organization.icon_media_id = None
        await self._db.flush()
        await self._db.refresh(organization)
        return organization

    async def _remove_icon_media(
        self, organization: Organization, *, delete_files: bool
    ) -> None:
        if organization.icon_media_id is None:
            return
        result = await self._db.execute(
            select(Media).where(Media.id == organization.icon_media_id)
        )
        media = result.scalar_one_or_none()
        if media and delete_files:
            path = self._root / media.storage_key
            if path.is_file():
                path.unlink(missing_ok=True)
        if media:
            await self._db.delete(media)
        organization.icon_media_id = None

    async def get_public_icon_media(self, media_id: UUID) -> Media:
        from app.services.media_public import get_public_media

        return await get_public_media(self._db, media_id)

    def resolve_media_path(self, media: Media) -> Path:
        path = self._root / media.storage_key
        if not path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media file missing",
            )
        return path