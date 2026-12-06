"""Public media delivery helpers."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import Media

PUBLIC_MEDIA_PURPOSES = frozenset(
    {"ORG_ICON", "GAME_SYSTEM_IMAGE", "NIGHT_TABLE_IMAGE", "AVATAR"}
)


async def get_public_media(db: AsyncSession, media_id: UUID) -> Media:
    result = await db.execute(select(Media).where(Media.id == media_id))
    media = result.scalar_one_or_none()
    if media is None or media.purpose not in PUBLIC_MEDIA_PURPOSES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media not found",
        )
    return media