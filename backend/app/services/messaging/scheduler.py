"""In-process scheduler for organisation messaging."""
from __future__ import annotations

import asyncio
import logging
import random
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.entity import (
    OrgChannelIntegration,
    OrgMessageRun,
    OrgMessageSchedule,
)
from app.domain.messaging.enums import (
    IntegrationStatus,
    MessageChannel,
    MessageType,
    RunOutcome,
)
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.dispatch import get_dispatcher
from app.services.messaging.dispatch_target import DispatchTarget
from app.services.messaging.message_types import get_message_definition
from app.services.messaging.schedule_due import (
    digest_has_content,
    digest_run_table_ids,
    is_schedule_due,
)

logger = logging.getLogger(__name__)

RETRY_DELAY = timedelta(minutes=5)
RUN_RETENTION = timedelta(days=90)


def _schedule_languages(schedule) -> list[str]:
    return list(schedule.languages or [])


async def _send_run_parts(
    run: OrgMessageRun,
    integration: OrgChannelIntegration,
    dispatcher,
    repo: MessagingRepository,
    now_utc: datetime,
    *,
    target: DispatchTarget | None = None,
) -> None:
    parts: list[str] = run.parts or []
    start_index = run.parts_sent or 0
    delay = getattr(dispatcher, "part_delay_seconds", 0) or 0
    try:
        for index in range(start_index, len(parts)):
            if index > start_index and delay > 0:
                jitter = random.uniform(0, min(delay * 0.25, 1.0))
                await asyncio.sleep(delay + jitter)
            await dispatcher.send_part(integration, parts[index], target=target)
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


async def _resolve_dispatch_target(
    repo: MessagingRepository,
    channel: MessageChannel,
    schedule: OrgMessageSchedule,
) -> DispatchTarget | None:
    if channel == MessageChannel.DISCORD:
        if not schedule.discord_webhook_id:
            return None
        webhook = await repo.get_discord_webhook(
            schedule.organization_id, schedule.discord_webhook_id
        )
        if not webhook:
            return None
        return DispatchTarget(discord_secret_encrypted=webhook.secret_encrypted)
    if channel == MessageChannel.WHATSAPP:
        if not schedule.whatsapp_group_jid:
            return None
        return DispatchTarget(whatsapp_group_jid=schedule.whatsapp_group_jid)
    if channel == MessageChannel.TELEGRAM:
        if not schedule.telegram_chat_id:
            return None
        chat = await repo.get_telegram_chat(
            schedule.organization_id, schedule.telegram_chat_id
        )
        if not chat:
            return None
        return DispatchTarget(telegram_chat_id=chat.chat_id)
    return None


async def _dispatch_channels_for_org(
    *,
    repo: MessagingRepository,
    organization_id: UUID,
    message_type: MessageType,
    schedule: OrgMessageSchedule,
    digest,
    languages: list[str],
    allowed_channels: set[str],
    table_ids: list[str],
    run_local_date,
    window_start: datetime,
    window_end: datetime,
    now_utc: datetime,
) -> None:
    integrations = await repo.list_enabled_integrations(organization_id)
    for integration in integrations:
        if integration.channel not in allowed_channels:
            continue
        try:
            channel = MessageChannel(integration.channel)
        except ValueError:
            continue
        dispatcher = get_dispatcher(channel)
        if not dispatcher:
            continue

        existing_today = await repo.get_run_for_local_date(
            organization_id,
            message_type,
            channel,
            run_local_date,
        )
        if existing_today:
            continue

        retrying = await repo.get_retrying_run(
            organization_id, message_type, channel
        )
        if retrying:
            await repo.create_run(
                organization_id=organization_id,
                message_type=message_type,
                channel=channel,
                run_local_date=run_local_date,
                window_start=window_start,
                window_end=window_end,
                table_ids=table_ids,
                outcome=RunOutcome.SKIPPED_CHANNEL.value,
                error="previous post still retrying",
            )
            continue

        target = await _resolve_dispatch_target(repo, channel, schedule)
        can_send = True
        if hasattr(dispatcher, "can_send"):
            can_send = dispatcher.can_send(integration, target=target)
        if not can_send:
            await repo.create_run(
                organization_id=organization_id,
                message_type=message_type,
                channel=channel,
                run_local_date=run_local_date,
                window_start=window_start,
                window_end=window_end,
                table_ids=table_ids,
                outcome=RunOutcome.SKIPPED_CHANNEL.value,
                error="destination not configured",
            )
            continue

        try:
            parts = dispatcher.render(digest, languages)
        except Exception as exc:
            logger.exception(
                "Rendering failed for org %s channel %s",
                organization_id,
                channel.value,
            )
            await repo.create_run(
                organization_id=organization_id,
                message_type=message_type,
                channel=channel,
                run_local_date=run_local_date,
                window_start=window_start,
                window_end=window_end,
                table_ids=table_ids,
                outcome=RunOutcome.FAILED.value,
                error=f"render failed: {exc}",
            )
            await repo.db.commit()
            continue

        run = await repo.create_run(
            organization_id=organization_id,
            message_type=message_type,
            channel=channel,
            run_local_date=run_local_date,
            window_start=window_start,
            window_end=window_end,
            table_ids=table_ids,
            outcome=RunOutcome.PREPARED.value,
            parts=parts,
        )
        try:
            await _send_run_parts(
                run, integration, dispatcher, repo, now_utc, target=target
            )
        except Exception:
            logger.exception(
                "Channel dispatch failed for org %s channel %s",
                organization_id,
                channel.value,
            )
        # Persist each channel's outcome right away: once a message has left
        # the building, a later failure must not roll back the record of it
        # (that is what made the scheduler resend every minute).
        await repo.db.commit()


async def run_due_digests(db: AsyncSession, now_utc: datetime | None = None) -> None:
    """Run due message jobs for all enabled schedules."""
    now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
    repo = MessagingRepository(db)
    schedules = await repo.list_all_enabled_schedules()

    for schedule in schedules:
        try:
            try:
                message_type = MessageType(schedule.message_type)
            except ValueError:
                continue
            definition = get_message_definition(message_type)
            if not definition:
                continue
            org = await repo.get_organization(schedule.organization_id)
            if not org:
                continue
            tz = ZoneInfo(org.timezone)
            now_local = now_utc.astimezone(tz)
            if not await is_schedule_due(
                db, schedule, now_utc=now_utc, tz_name=org.timezone
            ):
                continue

            run_local_date = now_local.date()
            existing = await repo.get_run_for_local_date(
                schedule.organization_id,
                message_type,
                MessageChannel.INTERNAL,
                run_local_date,
            )
            if existing:
                continue

            builder = definition.build_digest(db)
            digest = await builder.build(schedule.organization_id, now_utc=now_utc)
            languages = _schedule_languages(schedule)
            allowed_channels = set(schedule.channels or [])
            table_ids = digest_run_table_ids(digest)
            has_content = digest_has_content(digest, languages)
            outcome = (
                RunOutcome.PREPARED.value
                if has_content
                else RunOutcome.SKIPPED_EMPTY.value
            )
            await repo.create_run(
                organization_id=schedule.organization_id,
                message_type=message_type,
                channel=MessageChannel.INTERNAL,
                run_local_date=run_local_date,
                window_start=digest.window_start,
                window_end=digest.window_end,
                table_ids=table_ids,
                outcome=outcome,
            )
            # Claim today's run before contacting any channel, so an error in
            # one channel cannot make the next tick send everything again.
            await db.commit()

            if has_content:
                await _dispatch_channels_for_org(
                    repo=repo,
                    organization_id=schedule.organization_id,
                    message_type=message_type,
                    schedule=schedule,
                    digest=digest,
                    languages=languages,
                    allowed_channels=allowed_channels,
                    table_ids=table_ids,
                    run_local_date=run_local_date,
                    window_start=digest.window_start,
                    window_end=digest.window_end,
                    now_utc=now_utc,
                )

            await db.commit()
        except Exception:
            logger.exception(
                "Message job failed for org %s type %s",
                schedule.organization_id,
                schedule.message_type,
            )
            await db.rollback()


async def purge_old_runs(db: AsyncSession, now_utc: datetime | None = None) -> int:
    """Delete messaging log rows older than RUN_RETENTION."""
    now_utc = now_utc or datetime.now(tz=ZoneInfo("UTC"))
    deleted = await MessagingRepository(db).delete_runs_before(now_utc - RUN_RETENTION)
    await db.commit()
    return deleted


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
            if not integration or not integration.enabled:
                run.outcome = RunOutcome.FAILED.value
                run.error = "integration disabled"
                await db.commit()
                continue
            if channel == MessageChannel.WHATSAPP and not integration.secret_encrypted:
                run.outcome = RunOutcome.FAILED.value
                run.error = "WhatsApp not linked"
                await db.commit()
                continue
            if channel == MessageChannel.TELEGRAM and not integration.secret_encrypted:
                run.outcome = RunOutcome.FAILED.value
                run.error = "Telegram bot token not configured"
                await db.commit()
                continue
            try:
                message_type = MessageType(run.message_type)
            except ValueError:
                continue
            org_schedule = await repo.get_schedule(run.organization_id, message_type)
            if not org_schedule:
                run.outcome = RunOutcome.FAILED.value
                run.error = "schedule missing"
                await db.commit()
                continue
            target = await _resolve_dispatch_target(repo, channel, org_schedule)
            if not target:
                run.outcome = RunOutcome.FAILED.value
                run.error = "destination not configured"
                await db.commit()
                continue
            try:
                await _send_run_parts(
                    run, integration, dispatcher, repo, now_utc, target=target
                )
            except Exception:
                pass
            await db.commit()
        except Exception:
            logger.exception("Retry failed for run %s", run.id)
            await db.rollback()
