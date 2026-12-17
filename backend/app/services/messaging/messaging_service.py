"""Application service for organisation message schedules and previews."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.enums import MessageChannel, MessageType, ScheduleCadence
from app.domain.messaging.schemas import (
    DigestPreviewRead,
    MessageRunPage,
    MessageRunRead,
    MessageScheduleRead,
    MessageScheduleUpdate,
)
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.message_renderer import render_org_message
from app.services.messaging.message_types import (
    MESSAGE_TYPE_REGISTRY,
    get_message_definition,
    registered_message_types,
)


class MessagingService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)

    def _validate_schedule_payload(self, languages: List[str], channels: List[str]) -> None:
        valid_channels = {c.value for c in MessageChannel if c != MessageChannel.INTERNAL}
        if channels and any(ch not in valid_channels for ch in channels):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid channel",
            )
        if languages and not any(lang in ("en", "nl") for lang in languages):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one supported language is required",
            )

    async def _to_schedule_read(
        self, organization_id: UUID, message_type: MessageType
    ) -> MessageScheduleRead:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        definition = get_message_definition(message_type)
        if not definition:
            raise HTTPException(status_code=404, detail="Unknown message type")
        schedule = await self.repo.ensure_schedule(organization_id, message_type)
        latest = await self.repo.get_latest_run(
            organization_id, message_type, channel=MessageChannel.INTERNAL
        )
        return MessageScheduleRead(
            message_type=message_type.value,
            label_key=definition.label_key,
            description_key=definition.description_key,
            schedule_kind=definition.schedule_kind.value,
            cadence_configurable=definition.cadence_configurable,
            cadence=schedule.cadence or definition.default_cadence.value,
            send_weekday=schedule.send_weekday,
            enabled=schedule.enabled,
            local_send_time=schedule.local_send_time,
            channels=list(schedule.channels or []),
            languages=list(schedule.languages or []),
            discord_webhook_id=schedule.discord_webhook_id,
            whatsapp_group_jid=schedule.whatsapp_group_jid,
            whatsapp_group_name=schedule.whatsapp_group_name,
            telegram_chat_id=schedule.telegram_chat_id,
            timezone=org.timezone,
            updated_by_user_id=schedule.updated_by_user_id,
            last_run_outcome=latest.outcome if latest else None,
            last_run_date=latest.run_local_date if latest else None,
        )

    async def list_messages(self, organization_id: UUID) -> List[MessageScheduleRead]:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        items: List[MessageScheduleRead] = []
        for message_type in registered_message_types():
            await self.repo.ensure_schedule(organization_id, message_type)
        await self.db.commit()
        for message_type in registered_message_types():
            items.append(await self._to_schedule_read(organization_id, message_type))
        return items

    async def get_message(
        self, organization_id: UUID, message_type: MessageType
    ) -> MessageScheduleRead:
        return await self._to_schedule_read(organization_id, message_type)

    async def update_message(
        self,
        organization_id: UUID,
        message_type: MessageType,
        payload: MessageScheduleUpdate,
        user: User,
    ) -> MessageScheduleRead:
        definition = get_message_definition(message_type)
        if not definition:
            raise HTTPException(status_code=404, detail="Unknown message type")
        schedule = await self.repo.ensure_schedule(organization_id, message_type)
        data = payload.model_dump(exclude_unset=True)

        if "cadence" in data or "send_weekday" in data:
            if not definition.cadence_configurable:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cadence cannot be changed for this message type",
                )
        next_cadence = data.get("cadence", schedule.cadence)
        if next_cadence == ScheduleCadence.WEEKLY.value:
            if "send_weekday" in data:
                weekday = data["send_weekday"]
            else:
                weekday = schedule.send_weekday
            if weekday is None:
                weekday = definition.default_send_weekday
            if weekday is None or weekday < 0 or weekday > 6:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="send_weekday is required for weekly cadence (0=Monday)",
                )
        if data.get("cadence") == ScheduleCadence.DAILY.value:
            data["send_weekday"] = None

        next_languages = list(schedule.languages or [])
        next_channels = list(schedule.channels or [])
        if "languages" in data:
            next_languages = data["languages"]
        if "channels" in data:
            next_channels = data["channels"]
        if data.get("enabled", schedule.enabled) and not next_languages:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one language must be enabled",
            )
        self._validate_schedule_payload(next_languages, next_channels)

        if "enabled" in data:
            schedule.enabled = data["enabled"]
        if "local_send_time" in data:
            schedule.local_send_time = data["local_send_time"]
        if "cadence" in data:
            schedule.cadence = data["cadence"]
        if "send_weekday" in data:
            schedule.send_weekday = data["send_weekday"]
        if "languages" in data:
            schedule.languages = data["languages"]
        if "channels" in data:
            schedule.channels = data["channels"]
        if "discord_webhook_id" in data:
            webhook_id = data["discord_webhook_id"]
            if webhook_id is None:
                schedule.discord_webhook_id = None
            else:
                webhook = await self.repo.get_discord_webhook(organization_id, webhook_id)
                if not webhook:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Discord webhook not found",
                    )
                schedule.discord_webhook_id = webhook_id
        if "whatsapp_group_jid" in data:
            jid = data["whatsapp_group_jid"]
            if jid is None or jid == "":
                schedule.whatsapp_group_jid = None
                schedule.whatsapp_group_name = None
            elif jid != schedule.whatsapp_group_jid:
                from app.services.messaging.whatsapp_integration_service import (
                    WhatsAppIntegrationService,
                )

                wa_svc = WhatsAppIntegrationService(self.db)
                groups = await wa_svc.list_groups(organization_id)
                allowed = {g.jid for g in groups.candidates}
                if groups.auto_selected:
                    allowed.add(groups.auto_selected.jid)
                if jid not in allowed:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="WhatsApp group not in linked account",
                    )
                name = next(
                    (g.name for g in groups.candidates if g.jid == jid),
                    None,
                )
                if not name and groups.auto_selected and groups.auto_selected.jid == jid:
                    name = groups.auto_selected.name
                schedule.whatsapp_group_jid = jid
                schedule.whatsapp_group_name = name
        if "telegram_chat_id" in data:
            chat_row_id = data["telegram_chat_id"]
            if chat_row_id is None:
                schedule.telegram_chat_id = None
            else:
                chat = await self.repo.get_telegram_chat(organization_id, chat_row_id)
                if not chat:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Telegram chat not found",
                    )
                schedule.telegram_chat_id = chat_row_id
        schedule.updated_by_user_id = user.id
        await self.db.commit()
        return await self._to_schedule_read(organization_id, message_type)

    async def build_preview_digest(
        self,
        organization_id: UUID,
        message_type: MessageType,
        *,
        now_utc: Optional[datetime] = None,
    ):
        definition = get_message_definition(message_type)
        if not definition:
            raise HTTPException(status_code=404, detail="Unknown message type")
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        builder = definition.build_digest(self.db)
        run_local_date = now_utc.astimezone(ZoneInfo(org.timezone)).date()
        internal_run = await self.repo.get_run_for_local_date(
            organization_id,
            message_type,
            MessageChannel.INTERNAL,
            run_local_date,
        )
        if internal_run and internal_run.table_ids:
            digest = await builder.build_from_table_ids(
                organization_id,
                [UUID(str(t)) for t in internal_run.table_ids],
                now_utc=now_utc,
                window_start=internal_run.window_start,
                window_end=internal_run.window_end,
            )
        else:
            digest = await builder.build(organization_id, now_utc=now_utc)
        return digest, org

    async def preview_message(
        self,
        organization_id: UUID,
        message_type: MessageType,
        *,
        now_utc: Optional[datetime] = None,
    ) -> DigestPreviewRead:
        schedule = await self.repo.ensure_schedule(organization_id, message_type)
        now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
        digest, _org = await self.build_preview_digest(
            organization_id, message_type, now_utc=now_utc
        )
        languages = list(schedule.languages or [])
        parts: List[str] = []
        if languages:
            parts = render_org_message(digest, languages=languages)
        return DigestPreviewRead(
            target_date=digest.target_date,
            parts=parts,
            table_count=digest.table_count,
            empty=digest.is_empty,
            window_start=digest.window_start,
            window_end=digest.window_end,
        )

    async def list_runs(
        self,
        organization_id: UUID,
        message_type: Optional[MessageType] = None,
        limit: int = 50,
    ) -> List[MessageRunRead]:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        runs = await self.repo.list_runs(organization_id, limit=limit)
        if message_type is not None:
            runs = [r for r in runs if r.message_type == message_type.value]
        return [MessageRunRead.model_validate(run) for run in runs]

    async def list_run_page(
        self,
        organization_id: UUID,
        *,
        channel: Optional[str] = None,
        outcome: Optional[str] = None,
        message_type: Optional[str] = None,
        include_internal: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> MessageRunPage:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        runs, total = await self.repo.list_runs_page(
            organization_id,
            channel=channel,
            outcome=outcome,
            message_type=message_type,
            include_internal=include_internal,
            limit=limit,
            offset=offset,
        )
        return MessageRunPage(
            items=[MessageRunRead.model_validate(run) for run in runs],
            total=total,
            organization_timezone=org.timezone,
        )
