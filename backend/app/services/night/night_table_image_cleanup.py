"""Remove uploaded night table covers after the occurrence ends."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightOccurrence, NightTable
from app.services.night_table_image_service import NightTableImageService


async def purge_expired_night_table_uploads(
    db: AsyncSession,
    *,
    now_utc: datetime | None = None,
    commit: bool = True,
) -> int:
    now_utc = now_utc or datetime.now(tz=timezone.utc)
    svc = NightTableImageService(db)
    query = (
        select(NightTable, NightOccurrence)
        .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
        .where(
            NightTable.image_media_id.isnot(None),
            NightOccurrence.ends_at <= now_utc,
        )
    )
    updated = 0
    for table, _occ in (await db.execute(query)).all():
        if await svc.purge_uploaded_cover(table):
            updated += 1
    if updated and commit:
        await db.commit()
    return updated