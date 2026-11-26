"""In-process scheduler for organisation messaging."""
from __future__ import annotations

import asyncio
import logging
import random
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.entity import OrgChannelIntegration, OrgMessageRun
from app.domain.messaging.enums import (
    IntegrationStatus,
    MessageChannel,
    MessageType,
    RunOutcome,
)
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.digest_builder import OpenSeatDigestBuilder
from app.services.messaging.dispatch import get_dispatcher

logger = logging.getLogger(__name__)

RETRY_DELAY = timedelta(minutes=5)


def _enabled_languages(org) -> list[str]:
    languages: list[str] = []
    if org.message_lang_en:
        languages.append("en")
    if org.message_lang_nl:
        languages.append("nl")
    return languages


async def _send_run_parts(
    run: OrgMessageRun,
    integration: OrgChannelIntegration,
    dispatcher,
    repo: MessagingRepository,
    now_utc: datetime,
) -> None:
    parts: list[str] = run.parts or []
    start_index = run.parts_sent or 0
    delay = getattr(dispatcher, "part_delay_seconds", 0) or 0
    try:
        for index in range(start_index, len(parts)):
            if index > start_index and delay > 0:
                jitter = random.uniform(0, min(delay * 0.25, 1.0))
                await asyncio.sleep(delay + jitter)
            await dispatcher.send_part(integration, parts[index])
            run.parts_sent = index + 1
            await repo.db.flush()
        run.outcome = RunOutcome.SENT.value
        run.error = None
        run.next_attempt_at = None
        integration.status = IntegrationStatus.CONNECTED.value
        integration.last_success_at = now_utc
        integration.last_error = None
        integration.last_error_at = None
    except Exception as exc:
        run.attempts = (run.attempts or 0) + 1
        run.error = str(exc)
        if run.attempts >= 2:
            run.outcome = RunOutcome.FAILED.value
            run.next_attempt_at = None
            integration.status = IntegrationStatus.ERROR.value
            integration.last_error = str(exc)
            integration.last_error_at = now_utc
        else:
            run.outcome = RunOutcome.RETRYING.value
            run.next_attempt_at = now_utc + RETRY_DELAY
            integration.status = IntegrationStatus.ERROR.value
            integration.last_error = str(exc)
            integration.last_error_at = now_utc
        await repo.db.flush()
        raise


async def _dispatch_channels_for_org(
    *,
    repo: MessagingRepository,
    organization_id: UUID,
    digest,
    languages: list[str],
    table_ids: list[str],
    run_local_date,
    window_start: datetime,
    window_end: datetime,
    now_utc: datetime,
) -> None:
    integrations = await repo.list_enabled_integrations(organization_id)
    for integration in integrations:
        try:
            channel = MessageChannel(integration.channel)
        except ValueError:
            continue
        dispatcher = get_dispatcher(channel)
        if not dispatcher:
            continue

        existing_today = await repo.get_run_for_local_date(
            organization_id,
            MessageType.OPEN_SEAT_DIGEST,
            channel,
            run_local_date,
        )
        if existing_today:
            continue

        retrying = await repo.get_retrying_run(
            organization_id, MessageType.OPEN_SEAT_DIGEST, channel
        )
        if retrying:
            await repo.create_run(
                organization_id=organization_id,
                message_type=MessageType.OPEN_SEAT_DIGEST,
                channel=channel,
                run_local_date=run_local_date,
                window_start=window_start,
                window_end=window_end,
                table_ids=table_ids,
                outcome=RunOutcome.SKIPPED_CHANNEL.value,
                error="previous post still retrying",
            )
            continue

        can_send = True
        if hasattr(dispatcher, "can_send"):
            can_send = dispatcher.can_send(integration)
        if not can_send:
            await repo.create_run(
                organization_id=organization_id,
                message_type=MessageType.OPEN_SEAT_DIGEST,
                channel=channel,
                run_local_date=run_local_date,
                window_start=window_start,
                window_end=window_end,
                table_ids=table_ids,
                outcome=RunOutcome.SKIPPED_CHANNEL.value,
                error="session needs attention",
            )
            continue

        parts = dispatcher.render(digest, languages)
        run = await repo.create_run(
            organization_id=organization_id,
            message_type=MessageType.OPEN_SEAT_DIGEST,
            channel=channel,
            run_local_date=run_local_date,
            window_start=window_start,
            window_end=window_end,
            table_ids=table_ids,
            outcome=RunOutcome.PREPARED.value,
            parts=parts,
        )
        try:
            await _send_run_parts(run, integration, dispatcher, repo, now_utc)
        except Exception:
            logger.exception(
                "Channel dispatch failed for org %s channel %s",
                organization_id,
                channel.value,
            )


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

            run_local_date = now_local.date()
            existing = await repo.get_run_for_local_date(
                schedule.organization_id,
                MessageType.OPEN_SEAT_DIGEST,
                MessageChannel.INTERNAL,
                run_local_date,
            )
            if existing:
                continue

            digest = await builder.build(schedule.organization_id, now_utc=now_utc)
            languages = _enabled_languages(org)
            table_ids = [
                str(row.table_id)
                for group in digest.venue_groups
                for row in group.tables
            ]
            outcome = (
                RunOutcome.PREPARED.value
                if table_ids and languages
                else RunOutcome.SKIPPED_EMPTY.value
            )
            await repo.create_run(
                organization_id=schedule.organization_id,
                message_type=MessageType.OPEN_SEAT_DIGEST,
                channel=MessageChannel.INTERNAL,
                run_local_date=run_local_date,
                window_start=digest.window_start,
                window_end=digest.window_end,
                table_ids=table_ids,
                outcome=outcome,
            )

            if table_ids and languages:
                await _dispatch_channels_for_org(
                    repo=repo,
                    organization_id=schedule.organization_id,
                    digest=digest,
                    languages=languages,
                    table_ids=table_ids,
                    run_local_date=run_local_date,
                    window_start=digest.window_start,
                    window_end=digest.window_end,
                    now_utc=now_utc,
                )

            await db.commit()
        except Exception:
            logger.exception(
                "Open-seat digest failed for org %s", schedule.organization_id
            )
            await db.rollback()


async def run_due_retries(db: AsyncSession, now_utc: datetime | None = None) -> None:
    """Retry channel runs whose next_attempt_at has passed."""
    now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
    repo = MessagingRepository(db)
    due_runs = await repo.list_due_retries(now_utc)

    for run in due_runs:
        try:
            if not run.channel or run.channel == MessageChannel.INTERNAL.value:
                continue
            channel = MessageChannel(run.channel)
            dispatcher = get_dispatcher(channel)
            if not dispatcher:
                continue
            integration = await repo.get_integration(run.organization_id, channel)
            if not integration or not integration.enabled or not integration.secret_encrypted:
                run.outcome = RunOutcome.FAILED.value
                run.error = "integration disabled or missing webhook"
                await db.commit()
                continue
            try:
                await _send_run_parts(run, integration, dispatcher, repo, now_utc)
            except Exception:
                pass
            await db.commit()
        except Exception:
            logger.exception("Retry failed for run %s", run.id)
            await db.rollback()