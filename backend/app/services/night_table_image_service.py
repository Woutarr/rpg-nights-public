"""Upload and remove per-table session cover images."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.media.entity import Media
from app.domain.night.entity import NightOccurrence, NightTable
from app.services.image_upload_validation import validate_and_reencode_image
from app.services.organization_icon_service import _extension_for_mime

NIGHT_TABLE_IMAGE_PURPOSE = "NIGHT_TABLE_IMAGE"
NIGHT_TABLE_IMAGE_ENTITY_TYPE = "NIGHT_TABLE"


class NightTableImageService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._root = Path(settings.MEDIA_ROOT)

    async def assert_cover_editable(
        self, table: NightTable, now_utc: datetime | None = None
    ) -> None:
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        if table.occurrence_id is None:
            return
        occ = await self._db.get(NightOccurrence, table.occurrence_id)
        if occ is None:
            return
        ends_at = occ.ends_at
        if ends_at.tzinfo is None:
            ends_at = ends_at.replace(tzinfo=timezone.utc)
        if ends_at <= now_utc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This session has ended; cover image can no longer be changed",
            )

    async def set_image(
        self,
        table: NightTable,
        uploaded_by_user_id: UUID,
        file_bytes: bytes,
        file_name: str,
        content_type: str | None,
    ) -> NightTable:
        await self.assert_cover_editable(table)
        body, mime = validate_and_reencode_image(file_bytes)
        await self._remove_image_media(table, delete_files=True)

        media_id = uuid.uuid4()
        ext = _extension_for_mime(mime)
        rel_path = Path("night-tables") / str(table.id) / f"{media_id}{ext}"
        abs_path = self._root / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_bytes(body)

        media = Media(
            id=media_id,
            uploaded_by_user_id=uploaded_by_user_id,
            entity_type=NIGHT_TABLE_IMAGE_ENTITY_TYPE,
            entity_id=table.id,
            storage_key=str(rel_path),
            file_name=file_name or f"cover{ext}",
            mime_type=mime,
            file_size=len(body),
            purpose=NIGHT_TABLE_IMAGE_PURPOSE,
        )
        self._db.add(media)
        table.image_media_id = media_id
        table.image_external_url = None
        await self._db.flush()
        await self._db.refresh(table)
        return table

    async def delete_image(self, table: NightTable) -> NightTable:
        await self.assert_cover_editable(table)
        await self._remove_image_media(table, delete_files=True)
        table.image_media_id = None
        await self._db.flush()
        await self._db.refresh(table)
        return table

    async def set_external_url(
        self, table: NightTable, image_url: str | None
    ) -> NightTable:
        await self.assert_cover_editable(table)
        if image_url:
            await self._remove_image_media(table, delete_files=True)
            table.image_media_id = None
        table.image_external_url = image_url
        await self._db.flush()
        await self._db.refresh(table)
        return table

    async def purge_uploaded_cover(self, table: NightTable) -> bool:
        """Remove uploaded cover file and media row; returns True if something was removed."""
        if table.image_media_id is None:
            return False
        await self._remove_image_media(table, delete_files=True)
        table.image_media_id = None
        return True

    async def _remove_image_media(
        self, table: NightTable, *, delete_files: bool
    ) -> None:
        if table.image_media_id is None:
            return
        result = await self._db.execute(
            select(Media).where(Media.id == table.image_media_id)
        )
        media = result.scalar_one_or_none()
        if media and delete_files:
            path = self._root / media.storage_key
            if path.is_file():
                path.unlink(missing_ok=True)
        if media:
            await self._db.delete(media)
        table.image_media_id = None