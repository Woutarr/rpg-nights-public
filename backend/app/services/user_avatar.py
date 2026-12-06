"""User avatar URLs and uploads."""
from __future__ import annotations

import hashlib
import mimetypes
import uuid
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.media.entity import Media
from app.domain.user.entity import User
from app.services.image_upload_validation import validate_and_reencode_image
from app.services.media_urls import icon_url_for_media_id

AVATAR_PURPOSE = "AVATAR"
AVATAR_ENTITY_TYPE = "USER"


def gravatar_url_for_email(email: str, *, size: int = 128) -> str:
    normalized = (email or "").strip().lower()
    digest = hashlib.md5(normalized.encode("utf-8")).hexdigest()
    return f"https://www.gravatar.com/avatar/{digest}?d=identicon&s={size}"


def avatar_url_for_user(user: User) -> str:
    if user.avatar_media_id is not None:
        return icon_url_for_media_id(user.avatar_media_id) or gravatar_url_for_email(
            user.email
        )
    return gravatar_url_for_email(user.email)


def _extension_for_mime(mime_type: str) -> str:
    ext = mimetypes.guess_extension(mime_type, strict=False) or ""
    if mime_type == "image/jpeg" and ext in (".jpe", ".jpeg"):
        return ".jpg"
    if ext == ".jpe":
        return ".jpg"
    return ext or ".bin"


class UserAvatarService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._root = Path(settings.MEDIA_ROOT)

    async def set_avatar(
        self,
        user: User,
        file_bytes: bytes,
        file_name: str,
    ) -> User:
        body, mime = validate_and_reencode_image(file_bytes)
        await self._remove_avatar_media(user, delete_files=True)

        media_id = uuid.uuid4()
        ext = _extension_for_mime(mime)
        rel_path = Path("users") / str(user.id) / f"avatar-{media_id}{ext}"
        abs_path = self._root / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_bytes(body)

        media = Media(
            id=media_id,
            uploaded_by_user_id=user.id,
            entity_type=AVATAR_ENTITY_TYPE,
            entity_id=user.id,
            storage_key=str(rel_path),
            file_name=file_name or f"avatar{ext}",
            mime_type=mime,
            file_size=len(body),
            purpose=AVATAR_PURPOSE,
        )
        self._db.add(media)
        user.avatar_media_id = media_id
        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def delete_avatar(self, user: User) -> User:
        await self._remove_avatar_media(user, delete_files=True)
        user.avatar_media_id = None
        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def _remove_avatar_media(self, user: User, *, delete_files: bool) -> None:
        if user.avatar_media_id is None:
            return
        result = await self._db.execute(
            select(Media).where(Media.id == user.avatar_media_id)
        )
        media = result.scalar_one_or_none()
        if media and delete_files:
            path = self._root / media.storage_key
            if path.is_file():
                path.unlink(missing_ok=True)
        if media:
            await self._db.delete(media)
        user.avatar_media_id = None