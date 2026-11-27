"""Upload and remove game system catalog images."""
from __future__ import annotations

import uuid
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.media.entity import Media
from app.domain.night.entity import GameSystem
from app.services.organization_icon_service import (
    ALLOWED_ICON_MIMES,
    _extension_for_mime,
)

GAME_SYSTEM_IMAGE_PURPOSE = "GAME_SYSTEM_IMAGE"
GAME_SYSTEM_IMAGE_ENTITY_TYPE = "GAME_SYSTEM"


class GameSystemImageService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._root = Path(settings.MEDIA_ROOT)

    def _validate_upload(self, content_type: str | None, size: int) -> str:
        if not content_type or content_type not in ALLOWED_ICON_MIMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Image must be PNG, JPEG, or WebP",
            )
        if size <= 0 or size > settings.MEDIA_MAX_ICON_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Image must be at most {settings.MEDIA_MAX_ICON_BYTES} bytes",
            )
        return content_type

    async def set_image(
        self,
        game_system: GameSystem,
        uploaded_by_user_id: UUID,
        file_bytes: bytes,
        file_name: str,
        content_type: str | None,
    ) -> GameSystem:
        mime = self._validate_upload(content_type, len(file_bytes))
        await self._remove_image_media(game_system, delete_files=True)

        media_id = uuid.uuid4()
        ext = _extension_for_mime(mime)
        rel_path = Path("game-systems") / str(game_system.id) / f"{media_id}{ext}"
        abs_path = self._root / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_bytes(file_bytes)

        media = Media(
            id=media_id,
            uploaded_by_user_id=uploaded_by_user_id,
            entity_type=GAME_SYSTEM_IMAGE_ENTITY_TYPE,
            entity_id=game_system.id,
            storage_key=str(rel_path),
            file_name=file_name or f"cover{ext}",
            mime_type=mime,
            file_size=len(file_bytes),
            purpose=GAME_SYSTEM_IMAGE_PURPOSE,
        )
        self._db.add(media)
        game_system.image_media_id = media_id
        game_system.image_external_url = None
        await self._db.flush()
        await self._db.refresh(game_system)
        return game_system

    async def delete_image(self, game_system: GameSystem) -> GameSystem:
        await self._remove_image_media(game_system, delete_files=True)
        game_system.image_media_id = None
        await self._db.flush()
        await self._db.refresh(game_system)
        return game_system

    async def set_external_url(
        self, game_system: GameSystem, image_url: str | None
    ) -> GameSystem:
        if image_url:
            await self._remove_image_media(game_system, delete_files=True)
            game_system.image_media_id = None
        game_system.image_external_url = image_url
        await self._db.flush()
        await self._db.refresh(game_system)
        return game_system

    async def _remove_image_media(
        self, game_system: GameSystem, *, delete_files: bool
    ) -> None:
        if game_system.image_media_id is None:
            return
        result = await self._db.execute(
            select(Media).where(Media.id == game_system.image_media_id)
        )
        media = result.scalar_one_or_none()
        if media and delete_files:
            path = self._root / media.storage_key
            if path.is_file():
                path.unlink(missing_ok=True)
        if media:
            await self._db.delete(media)
        game_system.image_media_id = None

    def resolve_media_path(self, media: Media) -> Path:
        path = self._root / media.storage_key
        if not path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media file missing",
            )
        return path