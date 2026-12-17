"""Persistence access for organisation messaging."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, delete, exists, func, not_, select
from sqlalchemy.orm import aliased
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.entity import (
    OrgChannelIntegration,
    OrgDiscordWebhook,
    OrgMessageRun,
    OrgMessageSchedule,
    OrgTelegramChat,
    WhatsappAuthKey,
)
from app.domain.messaging.enums import MessageChannel, MessageType, RunOutcome
from app.domain.organization.entity import Organization


class MessagingRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_organization(self, organization_id: UUID) -> Optional[Organization]:
        result = await self.db.execute(
            select(Organization).where(Organization.id == organization_id)
        )
        return result.scalar_one_or_none()

    async def get_schedule(
        self, organization_id: UUID, message_type: MessageType
    ) -> Optional[OrgMessageSchedule]:
        result = await self.db.execute(
            select(OrgMessageSchedule).where(
                OrgMessageSchedule.organization_id == organization_id,
                OrgMessageSchedule.message_type == message_type.value,
            )
        )
        return result.scalar_one_or_none()

    async def ensure_schedule(
        self,
        organization_id: UUID,
        message_type: MessageType = MessageType.OPEN_SEAT_DIGEST,
    ) -> OrgMessageSchedule:
        schedule = await self.get_schedule(organization_id, message_type)
        if schedule:
            return schedule
        from app.services.messaging.message_types import get_message_definition

        definition = get_message_definition(message_type)
        default_cadence = "daily"
        default_weekday = None
        default_time = time(15, 0)
        if definition:
            default_cadence = definition.default_cadence.value
            default_weekday = definition.default_send_weekday
            default_time = definition.default_send_time
        schedule = OrgMessageSchedule(
            organization_id=organization_id,
            message_type=message_type.value,
            cadence=default_cadence,
            send_weekday=default_weekday,
            local_send_time=default_time,
            enabled=True,
            channels=[MessageChannel.DISCORD.value, MessageChannel.WHATSAPP.value],
            languages=["en"],
        )
        self.db.add(schedule)
        await self.db.flush()
        return schedule

    async def get_integration(
        self, organization_id: UUID, channel: MessageChannel
    ) -> Optional[OrgChannelIntegration]:
        result = await self.db.execute(
            select(OrgChannelIntegration).where(
                OrgChannelIntegration.organization_id == organization_id,
                OrgChannelIntegration.channel == channel.value,
            )
        )
        return result.scalar_one_or_none()

    async def ensure_integration(
        self, organization_id: UUID, channel: MessageChannel
    ) -> OrgChannelIntegration:
        integration = await self.get_integration(organization_id, channel)
        if integration:
            return integration
        integration = OrgChannelIntegration(
            organization_id=organization_id,
            channel=channel.value,
            enabled=False,
            status="NOT_CONNECTED",
        )
        self.db.add(integration)
        await self.db.flush()
        return integration

    async def list_enabled_integrations(
        self, organization_id: UUID
    ) -> List[OrgChannelIntegration]:
        result = await self.db.execute(
            select(OrgChannelIntegration).where(
                OrgChannelIntegration.organization_id == organization_id,
                OrgChannelIntegration.enabled.is_(True),
            )
        )
        rows = list(result.scalars().all())
        filtered: list[OrgChannelIntegration] = []
        for row in rows:
            if row.channel == MessageChannel.WHATSAPP.value:
                if row.secret_encrypted:
                    filtered.append(row)
            elif row.channel == MessageChannel.DISCORD.value:
                filtered.append(row)
            elif row.channel == MessageChannel.TELEGRAM.value:
                if row.secret_encrypted:
                    filtered.append(row)
        return filtered

    async def list_discord_webhooks(
        self, organization_id: UUID
    ) -> List[OrgDiscordWebhook]:
        result = await self.db.execute(
            select(OrgDiscordWebhook)
            .where(OrgDiscordWebhook.organization_id == organization_id)
            .order_by(OrgDiscordWebhook.label)
        )
        return list(result.scalars().all())

    async def count_discord_webhooks(self, organization_id: UUID) -> int:
        result = await self.db.execute(
            select(OrgDiscordWebhook).where(
                OrgDiscordWebhook.organization_id == organization_id
            )
        )
        return len(list(result.scalars().all()))

    async def get_discord_webhook(
        self, organization_id: UUID, webhook_id: UUID
    ) -> Optional[OrgDiscordWebhook]:
        result = await self.db.execute(
            select(OrgDiscordWebhook).where(
                OrgDiscordWebhook.organization_id == organization_id,
                OrgDiscordWebhook.id == webhook_id,
            )
        )
        return result.scalar_one_or_none()

    async def clear_schedules_discord_webhook(self, webhook_id: UUID) -> None:
        result = await self.db.execute(
            select(OrgMessageSchedule).where(
                OrgMessageSchedule.discord_webhook_id == webhook_id
            )
        )
        for schedule in result.scalars().all():
            schedule.discord_webhook_id = None
        await self.db.flush()

    async def list_telegram_chats(
        self, organization_id: UUID
    ) -> List[OrgTelegramChat]:
        result = await self.db.execute(
            select(OrgTelegramChat)
            .where(OrgTelegramChat.organization_id == organization_id)
            .order_by(OrgTelegramChat.label)
        )
        return list(result.scalars().all())

    async def count_telegram_chats(self, organization_id: UUID) -> int:
        result = await self.db.execute(
            select(OrgTelegramChat).where(
                OrgTelegramChat.organization_id == organization_id
            )
        )
        return len(list(result.scalars().all()))

    async def get_telegram_chat(
        self, organization_id: UUID, chat_row_id: UUID
    ) -> Optional[OrgTelegramChat]:
        result = await self.db.execute(
            select(OrgTelegramChat).where(
                OrgTelegramChat.organization_id == organization_id,
                OrgTelegramChat.id == chat_row_id,
            )
        )
        return result.scalar_one_or_none()

    async def clear_schedules_telegram_chat(self, chat_row_id: UUID) -> None:
        result = await self.db.execute(
            select(OrgMessageSchedule).where(
                OrgMessageSchedule.telegram_chat_id == chat_row_id
            )
        )
        for schedule in result.scalars().all():
            schedule.telegram_chat_id = None
        await self.db.flush()

    async def list_all_enabled_schedules(self) -> List[OrgMessageSchedule]:
        result = await self.db.execute(
            select(OrgMessageSchedule)
            .join(Organization, Organization.id == OrgMessageSchedule.organization_id)
            .where(
                OrgMessageSchedule.enabled.is_(True),
                Organization.archived_at.is_(None),
            )
        )
        return list(result.scalars().all())

    async def list_enabled_schedules(
        self, message_type: MessageType
    ) -> List[OrgMessageSchedule]:
        result = await self.db.execute(
            select(OrgMessageSchedule)
            .where(
                OrgMessageSchedule.message_type == message_type.value,
                OrgMessageSchedule.enabled.is_(True),
            )
            .order_by(OrgMessageSchedule.organization_id)
        )
        return list(result.scalars().all())

    async def get_run_for_local_date(
        self,
        organization_id: UUID,
        message_type: MessageType,
        channel: MessageChannel,
        run_local_date: date,
    ) -> Optional[OrgMessageRun]:
        result = await self.db.execute(
            select(OrgMessageRun).where(
                OrgMessageRun.organization_id == organization_id,
                OrgMessageRun.message_type == message_type.value,
                OrgMessageRun.channel == channel.value,
                OrgMessageRun.run_local_date == run_local_date,
                OrgMessageRun.is_test.is_(False),
            )
        )
        return result.scalar_one_or_none()

    async def get_latest_run(
        self,
        organization_id: UUID,
        message_type: MessageType,
        *,
        channel: Optional[MessageChannel] = None,
    ) -> Optional[OrgMessageRun]:
        q = select(OrgMessageRun).where(
            OrgMessageRun.organization_id == organization_id,
            OrgMessageRun.message_type == message_type.value,
            OrgMessageRun.is_test.is_(False),
        )
        if channel is not None:
            q = q.where(OrgMessageRun.channel == channel.value)
        result = await self.db.execute(
            q.order_by(OrgMessageRun.window_end.desc()).limit(1)
        )
        return result.scalar_one_or_none()

    async def get_retrying_run(
        self,
        organization_id: UUID,
        message_type: MessageType,
        channel: MessageChannel,
    ) -> Optional[OrgMessageRun]:
        result = await self.db.execute(
            select(OrgMessageRun)
            .where(
                OrgMessageRun.organization_id == organization_id,
                OrgMessageRun.message_type == message_type.value,
                OrgMessageRun.channel == channel.value,
                OrgMessageRun.outcome == RunOutcome.RETRYING.value,
                OrgMessageRun.is_test.is_(False),
            )
            .order_by(OrgMessageRun.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_due_retries(self, now_utc: datetime) -> List[OrgMessageRun]:
        result = await self.db.execute(
            select(OrgMessageRun)
            .join(Organization, Organization.id == OrgMessageRun.organization_id)
            .where(
                OrgMessageRun.outcome == RunOutcome.RETRYING.value,
                OrgMessageRun.next_attempt_at.isnot(None),
                OrgMessageRun.next_attempt_at <= now_utc,
                Organization.archived_at.is_(None),
            )
        )
        return list(result.scalars().all())

    async def create_run(
        self,
        *,
        organization_id: UUID,
        message_type: MessageType,
        channel: Optional[MessageChannel],
        run_local_date: date,
        window_start: datetime,
        window_end: datetime,
        table_ids: List[str],
        outcome: str,
        error: Optional[str] = None,
        parts: Optional[List[str]] = None,
        attempts: int = 0,
        parts_sent: int = 0,
        next_attempt_at: Optional[datetime] = None,
        is_test: bool = False,
    ) -> OrgMessageRun:
        run = OrgMessageRun(
            organization_id=organization_id,
            message_type=message_type.value,
            channel=channel.value if channel else None,
            run_local_date=run_local_date,
            window_start=window_start,
            window_end=window_end,
            table_ids=table_ids,
            outcome=outcome,
            error=error,
            parts=parts,
            attempts=attempts,
            parts_sent=parts_sent,
            next_attempt_at=next_attempt_at,
            is_test=is_test,
        )
        self.db.add(run)
        await self.db.flush()
        return run

    async def list_runs_page(
        self,
        organization_id: UUID,
        *,
        channel: Optional[str] = None,
        outcome: Optional[str] = None,
        message_type: Optional[str] = None,
        include_internal: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[List[OrgMessageRun], int]:
        conditions = [OrgMessageRun.organization_id == organization_id]
        if channel:
            conditions.append(OrgMessageRun.channel == channel)
        elif not include_internal:
            conditions.append(OrgMessageRun.channel.isnot(None))
            conditions.append(OrgMessageRun.channel != MessageChannel.INTERNAL.value)
        if outcome:
            conditions.append(OrgMessageRun.outcome == outcome)
        if message_type:
            conditions.append(OrgMessageRun.message_type == message_type)
        total = (
            await self.db.execute(
                select(func.count()).select_from(OrgMessageRun).where(*conditions)
            )
        ).scalar_one()
        result = await self.db.execute(
            select(OrgMessageRun)
            .where(*conditions)
            .order_by(OrgMessageRun.created_at.desc(), OrgMessageRun.id)
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), total

    async def delete_runs_before(self, cutoff: datetime) -> int:
        """Delete old runs, keeping the newest INTERNAL run per org and type.

        That row anchors the next digest window (resolve_message_window);
        without it a long-paused schedule would re-announce old tables.
        """
        newer = aliased(OrgMessageRun)
        is_window_anchor = and_(
            OrgMessageRun.channel == MessageChannel.INTERNAL.value,
            OrgMessageRun.is_test.is_(False),
            not_(
                exists().where(
                    newer.organization_id == OrgMessageRun.organization_id,
                    newer.message_type == OrgMessageRun.message_type,
                    newer.channel == MessageChannel.INTERNAL.value,
                    newer.is_test.is_(False),
                    newer.created_at > OrgMessageRun.created_at,
                )
            ),
        )
        result = await self.db.execute(
            delete(OrgMessageRun).where(
                OrgMessageRun.created_at < cutoff, not_(is_window_anchor)
            )
        )
        return result.rowcount or 0

    async def list_runs(
        self, organization_id: UUID, limit: int = 50
    ) -> List[OrgMessageRun]:
        result = await self.db.execute(
            select(OrgMessageRun)
            .where(OrgMessageRun.organization_id == organization_id)
            .order_by(OrgMessageRun.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_whatsapp_linked_organization_ids(self) -> List[UUID]:
        from app.domain.messaging.enums import IntegrationStatus

        result = await self.db.execute(
            select(OrgChannelIntegration.organization_id).where(
                OrgChannelIntegration.channel == MessageChannel.WHATSAPP.value,
                OrgChannelIntegration.secret_encrypted.isnot(None),
                # A failed send or exhausted retries leave a usable session behind;
                # logging out removes the creds, so dead ones are not listed.
                OrgChannelIntegration.status.in_(
                    [
                        IntegrationStatus.CONNECTED.value,
                        IntegrationStatus.ERROR.value,
                        IntegrationStatus.NEEDS_ATTENTION.value,
                    ]
                ),
            )
        )
        return list(result.scalars().all())

    async def get_whatsapp_keys(
        self, organization_id: UUID, *, category: Optional[str] = None
    ) -> List[WhatsappAuthKey]:
        q = select(WhatsappAuthKey).where(
            WhatsappAuthKey.organization_id == organization_id
        )
        if category is not None:
            q = q.where(WhatsappAuthKey.category == category)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def upsert_whatsapp_key(
        self,
        organization_id: UUID,
        category: str,
        key_id: str,
        value_encrypted: str,
    ) -> WhatsappAuthKey:
        result = await self.db.execute(
            select(WhatsappAuthKey).where(
                WhatsappAuthKey.organization_id == organization_id,
                WhatsappAuthKey.category == category,
                WhatsappAuthKey.key_id == key_id,
            )
        )
        row = result.scalar_one_or_none()
        if row:
            row.value_encrypted = value_encrypted
        else:
            row = WhatsappAuthKey(
                organization_id=organization_id,
                category=category,
                key_id=key_id,
                value_encrypted=value_encrypted,
            )
            self.db.add(row)
        await self.db.flush()
        return row

    async def delete_whatsapp_key(
        self, organization_id: UUID, category: str, key_id: str
    ) -> None:
        await self.db.execute(
            delete(WhatsappAuthKey).where(
                WhatsappAuthKey.organization_id == organization_id,
                WhatsappAuthKey.category == category,
                WhatsappAuthKey.key_id == key_id,
            )
        )

    async def delete_whatsapp_keys(self, organization_id: UUID) -> None:
        await self.db.execute(
            delete(WhatsappAuthKey).where(
                WhatsappAuthKey.organization_id == organization_id
            )
        )

    async def list_setup_requested_integrations(
        self, organization_ids: Optional[List[UUID]] = None
    ) -> List[OrgChannelIntegration]:
        q = select(OrgChannelIntegration).where(
            OrgChannelIntegration.channel == MessageChannel.WHATSAPP.value,
            OrgChannelIntegration.secret_encrypted.is_(None),
        )
        if organization_ids is not None:
            q = q.where(OrgChannelIntegration.organization_id.in_(organization_ids))
        result = await self.db.execute(q)
        rows = list(result.scalars().all())
        filtered: list[OrgChannelIntegration] = []
        for row in rows:
            cfg = row.config or {}
            if cfg.get("setup_requested_at") and not cfg.get("revoked_at"):
                filtered.append(row)
        return filtered

    async def list_integrations_needing_attention(
        self, organization_ids: Optional[List[UUID]] = None
    ) -> List[OrgChannelIntegration]:
        from app.domain.messaging.enums import IntegrationStatus

        q = select(OrgChannelIntegration).where(
            OrgChannelIntegration.status == IntegrationStatus.NEEDS_ATTENTION.value
        )
        if organization_ids is not None:
            q = q.where(OrgChannelIntegration.organization_id.in_(organization_ids))
        result = await self.db.execute(q)
        return list(result.scalars().all())
