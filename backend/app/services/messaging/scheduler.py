"""In-process scheduler for organisation messaging."""
from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.enums import MessageChannel, MessageType, RunOutcome
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.digest_builder import OpenSeatDigestBuilder
from app.services.messaging.digest_renderer import render_open_seat_digest
from app.services.messaging.dispatch import get_dispatchers

logger = logging.getLogger(__name__)


def _enabled_languages(org) -> list[str]:
    languages: list[str] = []
    if org.message_lang_en:
        languages.append("en")
    if org.message_lang_nl:
        languages.append("nl")
    return languages


async def run_due_digests(db: AsyncSession, now_utc: datetime | None = None) -> None:
    """Run open-seat digest jobs for all orgs whose local send time has passed."""
    now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
    repo = MessagingRepository(db)
    builder = OpenSeatDigestBuilder(db)
    schedules = await repo.list_enabled_schedules(MessageType.OPEN_SEAT_DIGEST)

    for schedule in schedules:
        try:
            org = await repo.get_organization(schedule.organization_id)
            if not org:
                continue
            tz = ZoneInfo(org.timezone)
            now_local = now_utc.astimezone(tz)
            if now_local.time() < schedule.local_send_time:
                continue

            existing = await repo.get_run_for_local_date(
                schedule.organization_id,
                MessageType.OPEN_SEAT_DIGEST,
                MessageChannel.INTERNAL,
                now_local.date(),
            )
            if existing:
                continue

            digest = await builder.build(schedule.organization_id, now_utc=now_utc)
            languages = _enabled_languages(org)
            parts: list[str] = []
            outcome = RunOutcome.SKIPPED_EMPTY.value
            if not digest.is_empty and languages:
                parts = render_open_seat_digest(digest, languages=languages)
                outcome = RunOutcome.PREPARED.value

            table_ids = [
                str(row.table_id)
                for group in digest.venue_groups
                for row in group.tables
            ]
            await repo.create_run(
                organization_id=schedule.organization_id,
                message_type=MessageType.OPEN_SEAT_DIGEST,
                channel=MessageChannel.INTERNAL,
                run_local_date=now_local.date(),
                window_start=digest.window_start,
                window_end=digest.window_end,
                table_ids=table_ids,
                outcome=outcome,
            )

            if parts:
                for dispatcher in get_dispatchers():
                    try:
                        await dispatcher.send_parts(
                            str(schedule.organization_id),
                            parts,
                        )
                    except Exception as exc:
                        logger.exception(
                            "Digest dispatch failed for org %s channel %s",
                            schedule.organization_id,
                            dispatcher.channel,
                        )
                        await repo.create_run(
                            organization_id=schedule.organization_id,
                            message_type=MessageType.OPEN_SEAT_DIGEST,
                            channel=dispatcher.channel,
                            run_local_date=now_local.date(),
                            window_start=digest.window_start,
                            window_end=digest.window_end,
                            table_ids=table_ids,
                            outcome=RunOutcome.FAILED.value,
                            error=str(exc),
                        )

            await db.commit()
        except Exception:
            logger.exception(
                "Open-seat digest failed for org %s", schedule.organization_id
            )
            await db.rollback()