"""Application service for organisation messaging settings and previews."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.enums import MessageType
from app.domain.messaging.schemas import (
    DigestPreviewRead,
    MessageRunRead,
    MessagingSettingsRead,
    MessagingSettingsUpdate,
)
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.digest_builder import OpenSeatDigestBuilder
from app.services.messaging.digest_renderer import render_open_seat_digest


class MessagingService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)
        self.builder = OpenSeatDigestBuilder(db)

    def _languages(self, org) -> List[str]:
        langs: List[str] = []
        if org.message_lang_en:
            langs.append("en")
        if org.message_lang_nl:
            langs.append("nl")
        return langs

    async def get_settings(self, organization_id: UUID) -> MessagingSettingsRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        schedule = await self.repo.ensure_schedule(organization_id)
        await self.db.commit()
        return MessagingSettingsRead(
            message_lang_en=org.message_lang_en,
            message_lang_nl=org.message_lang_nl,
            local_send_time=schedule.local_send_time,
            schedule_enabled=schedule.enabled,
            timezone=org.timezone,
            updated_by_user_id=schedule.updated_by_user_id,
        )

    async def update_settings(
        self,
        organization_id: UUID,
        payload: MessagingSettingsUpdate,
        user: User,
    ) -> MessagingSettingsRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")

        data = payload.model_dump(exclude_unset=True)
        if "message_lang_en" in data:
            org.message_lang_en = data["message_lang_en"]
        if "message_lang_nl" in data:
            org.message_lang_nl = data["message_lang_nl"]

        en = org.message_lang_en
        nl = org.message_lang_nl
        if not en and not nl:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one digest language must be enabled",
            )

        schedule = await self.repo.ensure_schedule(organization_id)
        if "local_send_time" in data:
            schedule.local_send_time = data["local_send_time"]
        if "schedule_enabled" in data:
            schedule.enabled = data["schedule_enabled"]
        schedule.updated_by_user_id = user.id

        await self.db.commit()
        await self.db.refresh(org)
        await self.db.refresh(schedule)
        return await self.get_settings(organization_id)

    async def preview_digest(
        self,
        organization_id: UUID,
        *,
        now_utc: Optional[datetime] = None,
    ) -> DigestPreviewRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")

        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        digest = await self.builder.build(organization_id, now_utc=now_utc)
        languages = self._languages(org)
        parts = (
            render_open_seat_digest(digest, languages=languages)
            if languages
            else []
        )
        return DigestPreviewRead(
            target_date=digest.target_date,
            parts=parts,
            table_count=digest.table_count,
            empty=digest.is_empty,
            window_start=digest.window_start,
            window_end=digest.window_end,
        )

    async def list_runs(self, organization_id: UUID, limit: int = 50) -> List[MessageRunRead]:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        runs = await self.repo.list_runs(organization_id, limit=limit)
        return [MessageRunRead.model_validate(run) for run in runs]