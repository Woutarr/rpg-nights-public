"""Persistence access for organisation messaging."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.entity import OrgMessageRun, OrgMessageSchedule
from app.domain.messaging.enums import MessageChannel, MessageType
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
        schedule = OrgMessageSchedule(
            organization_id=organization_id,
            message_type=message_type.value,
            local_send_time=time(15, 0),
            enabled=True,
        )
        self.db.add(schedule)
        await self.db.flush()
        return schedule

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
            )
        )
        return result.scalar_one_or_none()

    async def get_latest_run(
        self,
        organization_id: UUID,
        message_type: MessageType,
    ) -> Optional[OrgMessageRun]:
        result = await self.db.execute(
            select(OrgMessageRun)
            .where(
                OrgMessageRun.organization_id == organization_id,
                OrgMessageRun.message_type == message_type.value,
            )
            .order_by(OrgMessageRun.window_end.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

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
        )
        self.db.add(run)
        await self.db.flush()
        return run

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