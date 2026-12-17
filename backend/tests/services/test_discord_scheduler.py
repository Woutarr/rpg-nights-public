"""Scheduler tests for Discord dispatch and shared _send_run_parts behaviour."""
from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret
from app.domain.messaging.entity import OrgChannelIntegration, OrgMessageRun, OrgMessageSchedule
from app.domain.messaging.enums import (
    IntegrationStatus,
    MessageChannel,
    MessageType,
    RunOutcome,
)
from app.domain.organization.entity import Organization
from app.services.messaging.digest_types import OpenSeatDigest
from app.services.messaging.dispatch import clear_dispatchers, register_dispatcher
from app.services.messaging.discord.dispatcher import DiscordDispatcher
from app.services.messaging.messaging_service import MessagingService
from app.services.messaging.scheduler import (
    RETRY_DELAY,
    _dispatch_channels_for_org,
    _send_run_parts,
    run_due_digests,
    run_due_retries,
)
from app.infrastructure.messaging_repository import MessagingRepository


WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnop"


class FakeDispatcher:
    channel = MessageChannel.DISCORD

    def __init__(self, *, fail_on_call: int | None = None, parts: list[str] | None = None):
        self.sent: list[str] = []
        self._fail_on_call = fail_on_call
        self._call_index = 0
        self._parts = parts or ["hello"]

    def render(self, digest: OpenSeatDigest, languages: list[str]) -> list[str]:
        return list(self._parts)

    async def send_part(
        self,
        integration: OrgChannelIntegration,
        text: str,
        *,
        target=None,
    ) -> None:
        self._call_index += 1
        if self._fail_on_call is not None and self._call_index == self._fail_on_call:
            raise RuntimeError("send failed")
        self.sent.append(text)


class _RecordingTransport(httpx.AsyncBaseTransport):
    def __init__(self) -> None:
        self.calls = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        return httpx.Response(204, request=request)


def _empty_digest(org_id) -> OpenSeatDigest:
    now = datetime.now(tz=ZoneInfo("UTC"))
    return OpenSeatDigest(
        organization_id=org_id,
        org_slug="test",
        target_date=None,
        venue_groups=[],
        window_start=now - timedelta(hours=1),
        window_end=now,
    )


@pytest.fixture
async def sched_org(db_session: AsyncSession) -> Organization:
    org = Organization(
        id=uuid4(),
        name="Sched Org",
        slug="sched-org",
        is_public=True,
    )
    db_session.add(org)
    await db_session.flush()
    schedule = OrgMessageSchedule(
        organization_id=org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        enabled=True,
        languages=["en"],
        channels=[MessageChannel.DISCORD.value, MessageChannel.WHATSAPP.value],
        local_send_time=time(0, 0),
    )
    db_session.add(schedule)
    await db_session.flush()
    return org


@pytest.mark.asyncio
async def test_send_run_parts_sent(db_session: AsyncSession, sched_org: Organization):
    dispatcher = FakeDispatcher(parts=["a", "b"])
    integration = OrgChannelIntegration(
        organization_id=sched_org.id,
        channel=MessageChannel.DISCORD.value,
        enabled=True,
        secret_encrypted=encrypt_secret(WEBHOOK),
        status=IntegrationStatus.NOT_CONNECTED.value,
    )
    run = OrgMessageRun(
        organization_id=sched_org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        channel=MessageChannel.DISCORD.value,
        run_local_date=date.today(),
        window_start=datetime.now(tz=ZoneInfo("UTC")),
        window_end=datetime.now(tz=ZoneInfo("UTC")),
        table_ids=[],
        outcome=RunOutcome.PREPARED.value,
        parts=["a", "b"],
        parts_sent=0,
    )
    db_session.add(integration)
    db_session.add(run)
    await db_session.flush()

    now = datetime.now(tz=ZoneInfo("UTC"))
    repo = MessagingRepository(db_session)
    await _send_run_parts(run, integration, dispatcher, repo, now)

    assert run.outcome == RunOutcome.SENT.value
    assert run.parts_sent == 2
    assert dispatcher.sent == ["a", "b"]
    assert integration.status == IntegrationStatus.CONNECTED.value


@pytest.mark.asyncio
async def test_send_run_parts_resume_after_partial(db_session: AsyncSession, sched_org: Organization):
    dispatcher = FakeDispatcher(parts=["a", "b", "c"])
    integration = OrgChannelIntegration(
        organization_id=sched_org.id,
        channel=MessageChannel.DISCORD.value,
        enabled=True,
        secret_encrypted=encrypt_secret(WEBHOOK),
        status=IntegrationStatus.ERROR.value,
    )
    run = OrgMessageRun(
        organization_id=sched_org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        channel=MessageChannel.DISCORD.value,
        run_local_date=date.today(),
        window_start=datetime.now(tz=ZoneInfo("UTC")),
        window_end=datetime.now(tz=ZoneInfo("UTC")),
        table_ids=[],
        outcome=RunOutcome.RETRYING.value,
        parts=["a", "b", "c"],
        parts_sent=1,
        attempts=1,
    )
    db_session.add(integration)
    db_session.add(run)
    await db_session.flush()

    repo = MessagingRepository(db_session)
    now = datetime.now(tz=ZoneInfo("UTC"))
    await _send_run_parts(run, integration, dispatcher, repo, now)

    assert run.outcome == RunOutcome.SENT.value
    assert run.parts_sent == 3
    assert dispatcher.sent == ["b", "c"]


@pytest.mark.asyncio
async def test_send_run_parts_retry_then_fail(db_session: AsyncSession, sched_org: Organization):
    dispatcher = FakeDispatcher(fail_on_call=1)
    integration = OrgChannelIntegration(
        organization_id=sched_org.id,
        channel=MessageChannel.DISCORD.value,
        enabled=True,
        secret_encrypted=encrypt_secret(WEBHOOK),
        status=IntegrationStatus.NOT_CONNECTED.value,
    )
    run = OrgMessageRun(
        organization_id=sched_org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        channel=MessageChannel.DISCORD.value,
        run_local_date=date.today(),
        window_start=datetime.now(tz=ZoneInfo("UTC")),
        window_end=datetime.now(tz=ZoneInfo("UTC")),
        table_ids=[],
        outcome=RunOutcome.PREPARED.value,
        parts=["only"],
        parts_sent=0,
    )
    db_session.add(integration)
    db_session.add(run)
    await db_session.flush()

    repo = MessagingRepository(db_session)
    now = datetime.now(tz=ZoneInfo("UTC"))

    with pytest.raises(RuntimeError):
        await _send_run_parts(run, integration, dispatcher, repo, now)
    assert run.outcome == RunOutcome.RETRYING.value
    assert run.next_attempt_at == now + RETRY_DELAY

    dispatcher2 = FakeDispatcher(fail_on_call=1)
    with pytest.raises(RuntimeError):
        await _send_run_parts(run, integration, dispatcher2, repo, now)
    assert run.outcome == RunOutcome.FAILED.value
    assert integration.status == IntegrationStatus.ERROR.value


@pytest.mark.asyncio
async def test_dispatch_skipped_when_previous_retrying(
    db_session: AsyncSession, sched_org: Organization
):
    clear_dispatchers()
    dispatcher = FakeDispatcher()
    register_dispatcher(dispatcher)

    integration = OrgChannelIntegration(
        organization_id=sched_org.id,
        channel=MessageChannel.DISCORD.value,
        enabled=True,
        secret_encrypted=encrypt_secret(WEBHOOK),
        status=IntegrationStatus.ERROR.value,
    )
    db_session.add(integration)
    await db_session.flush()

    retrying = OrgMessageRun(
        organization_id=sched_org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        channel=MessageChannel.DISCORD.value,
        run_local_date=date.today() - timedelta(days=1),
        window_start=datetime.now(tz=ZoneInfo("UTC")),
        window_end=datetime.now(tz=ZoneInfo("UTC")),
        table_ids=["t1"],
        outcome=RunOutcome.RETRYING.value,
        parts=["x"],
    )
    db_session.add(retrying)
    await db_session.commit()

    repo = MessagingRepository(db_session)
    digest = _empty_digest(sched_org.id)
    now = datetime.now(tz=ZoneInfo("UTC"))
    schedule = (
        await db_session.execute(
            select(OrgMessageSchedule).where(
                OrgMessageSchedule.organization_id == sched_org.id
            )
        )
    ).scalar_one()
    await _dispatch_channels_for_org(
        repo=repo,
        organization_id=sched_org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST,
        schedule=schedule,
        digest=digest,
        languages=["en"],
        allowed_channels={MessageChannel.DISCORD.value},
        table_ids=["t1"],
        run_local_date=date.today(),
        window_start=digest.window_start,
        window_end=digest.window_end,
        now_utc=now,
    )

    result = await db_session.execute(
        select(OrgMessageRun).where(
            OrgMessageRun.organization_id == sched_org.id,
            OrgMessageRun.outcome == RunOutcome.SKIPPED_CHANNEL.value,
        )
    )
    skipped = result.scalar_one()
    assert "retrying" in (skipped.error or "").lower()
    assert not dispatcher.sent
    clear_dispatchers()


@pytest.mark.asyncio
async def test_dispatch_per_org_isolation(db_session: AsyncSession):
    clear_dispatchers()
    dispatcher = FakeDispatcher()
    register_dispatcher(dispatcher)

    org_a = Organization(id=uuid4(), name="A", slug="org-a", is_public=True)
    org_b = Organization(id=uuid4(), name="B", slug="org-b", is_public=True)
    db_session.add_all([org_a, org_b])
    await db_session.flush()

    for org in (org_a, org_b):
        db_session.add(
            OrgChannelIntegration(
                organization_id=org.id,
                channel=MessageChannel.DISCORD.value,
                enabled=True,
                secret_encrypted=encrypt_secret(WEBHOOK),
            )
        )
    await db_session.commit()

    schedule_a = OrgMessageSchedule(
        organization_id=org_a.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        enabled=True,
        languages=["en"],
        channels=[MessageChannel.DISCORD.value],
        local_send_time=time(0, 0),
    )
    schedule_b = OrgMessageSchedule(
        organization_id=org_b.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        enabled=True,
        languages=["en"],
        channels=[MessageChannel.DISCORD.value],
        local_send_time=time(0, 0),
    )
    db_session.add_all([schedule_a, schedule_b])
    await db_session.flush()

    repo = MessagingRepository(db_session)
    digest_a = _empty_digest(org_a.id)
    now = datetime.now(tz=ZoneInfo("UTC"))
    await _dispatch_channels_for_org(
        repo=repo,
        organization_id=org_a.id,
        message_type=MessageType.OPEN_SEAT_DIGEST,
        schedule=schedule_a,
        digest=digest_a,
        languages=["en"],
        allowed_channels={MessageChannel.DISCORD.value},
        table_ids=["t"],
        run_local_date=date.today(),
        window_start=digest_a.window_start,
        window_end=digest_a.window_end,
        now_utc=now,
    )
    assert len(dispatcher.sent) >= 1
    sent_after_a = len(dispatcher.sent)

    await _dispatch_channels_for_org(
        repo=repo,
        organization_id=org_b.id,
        message_type=MessageType.OPEN_SEAT_DIGEST,
        schedule=schedule_b,
        digest=_empty_digest(org_b.id),
        languages=["en"],
        allowed_channels={MessageChannel.DISCORD.value},
        table_ids=["t2"],
        run_local_date=date.today(),
        window_start=now - timedelta(hours=1),
        window_end=now,
        now_utc=now,
    )
    assert len(dispatcher.sent) > sent_after_a
    clear_dispatchers()


@pytest.mark.asyncio
async def test_preview_uses_internal_run_table_ids(db_session: AsyncSession, sched_org: Organization):
    now = datetime.now(tz=ZoneInfo("UTC"))
    run = OrgMessageRun(
        organization_id=sched_org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        channel=MessageChannel.INTERNAL.value,
        run_local_date=now.astimezone(ZoneInfo(sched_org.timezone)).date(),
        window_start=now - timedelta(hours=2),
        window_end=now,
        table_ids=[str(uuid4())],
        outcome=RunOutcome.PREPARED.value,
    )
    db_session.add(run)
    await db_session.commit()

    service = MessagingService(db_session)
    digest, _ = await service.build_preview_digest(
        sched_org.id, MessageType.OPEN_SEAT_DIGEST, now_utc=now
    )
    assert digest.window_start == run.window_start
    assert digest.window_end == run.window_end


@pytest.mark.asyncio
async def test_run_due_retries_disabled_integration(
    db_session: AsyncSession, sched_org: Organization
):
    clear_dispatchers()
    transport = _RecordingTransport()
    register_dispatcher(
        DiscordDispatcher(
            client=__import__(
                "app.infrastructure.discord_client", fromlist=["DiscordWebhookClient"]
            ).DiscordWebhookClient(transport=transport)
        )
    )

    integration = OrgChannelIntegration(
        organization_id=sched_org.id,
        channel=MessageChannel.DISCORD.value,
        enabled=False,
        secret_encrypted=encrypt_secret(WEBHOOK),
    )
    run = OrgMessageRun(
        organization_id=sched_org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        channel=MessageChannel.DISCORD.value,
        run_local_date=date.today(),
        window_start=datetime.now(tz=ZoneInfo("UTC")),
        window_end=datetime.now(tz=ZoneInfo("UTC")),
        table_ids=[],
        outcome=RunOutcome.RETRYING.value,
        parts=["p"],
        next_attempt_at=datetime.now(tz=ZoneInfo("UTC")) - timedelta(minutes=1),
    )
    db_session.add(integration)
    db_session.add(run)
    await db_session.commit()

    await run_due_retries(db_session, now_utc=datetime.now(tz=ZoneInfo("UTC")))
    await db_session.refresh(run)
    assert run.outcome == RunOutcome.FAILED.value
    assert transport.calls == 0
    clear_dispatchers()


@pytest.mark.asyncio
async def test_scheduler_due_run_sends_discord(db_session: AsyncSession):
    clear_dispatchers()
    transport = _RecordingTransport()
    register_dispatcher(
        DiscordDispatcher(
            client=__import__(
                "app.infrastructure.discord_client", fromlist=["DiscordWebhookClient"]
            ).DiscordWebhookClient(transport=transport)
        )
    )

    org = Organization(
        id=uuid4(),
        name="Discord Org",
        slug="discord-org",
        is_public=True,
    )
    db_session.add(org)
    await db_session.flush()

    db_session.add(
        OrgMessageSchedule(
            organization_id=org.id,
            message_type=MessageType.OPEN_SEAT_DIGEST.value,
            local_send_time=time(0, 0),
            enabled=True,
            languages=["en"],
            channels=[MessageChannel.DISCORD.value],
        )
    )
    db_session.add(
        OrgChannelIntegration(
            organization_id=org.id,
            channel=MessageChannel.DISCORD.value,
            enabled=True,
            secret_encrypted=encrypt_secret(WEBHOOK),
            status="NOT_CONNECTED",
        )
    )
    await db_session.commit()

    await run_due_digests(db_session, now_utc=datetime.now(tz=ZoneInfo("UTC")))
    clear_dispatchers()

class _WhatsAppFake(FakeDispatcher):
    channel = MessageChannel.WHATSAPP

    def can_send(self, integration, *, target=None) -> bool:
        return True


class _BrokenRenderDispatcher(FakeDispatcher):
    channel = MessageChannel.DISCORD

    def render(self, digest, languages):
        raise TypeError("render exploded")


@pytest.mark.asyncio
async def test_failing_channel_does_not_cause_resend_on_other_channel(
    db_session: AsyncSession, sched_org: Organization, monkeypatch
):
    """Regression: a Discord render error rolled back the day's runs, so the
    scheduler resent the WhatsApp digest on every tick."""
    import dataclasses

    from app.domain.organization.entity import Organization as _Org  # noqa: F401
    from app.services.messaging import scheduler as scheduler_module
    from app.services.messaging.digest_types import DigestTableRow, DigestVenueGroup

    clear_dispatchers()
    whatsapp = _WhatsAppFake(parts=["wa"])
    register_dispatcher(whatsapp)
    register_dispatcher(_BrokenRenderDispatcher())

    schedule = (
        await db_session.execute(
            select(OrgMessageSchedule).where(
                OrgMessageSchedule.organization_id == sched_org.id
            )
        )
    ).scalar_one()
    schedule.whatsapp_group_jid = "123@g.us"
    db_session.add_all(
        [
            OrgChannelIntegration(
                organization_id=sched_org.id,
                channel=MessageChannel.WHATSAPP.value,
                enabled=True,
                secret_encrypted=encrypt_secret("session"),
                status=IntegrationStatus.CONNECTED.value,
            ),
            OrgChannelIntegration(
                organization_id=sched_org.id,
                channel=MessageChannel.DISCORD.value,
                enabled=True,
                status=IntegrationStatus.NOT_CONNECTED.value,
            ),
        ]
    )
    await db_session.commit()

    venue_id = uuid4()
    digest = _empty_digest(sched_org.id)
    digest.venue_groups = [
        DigestVenueGroup(
            venue_id=venue_id,
            venue_name="Hall",
            tables=[
                DigestTableRow(
                    table_id=uuid4(),
                    title="T",
                    confirmed_count=1,
                    max_players=4,
                    venue_id=venue_id,
                    venue_name="Hall",
                    room_name=None,
                    table_label=None,
                )
            ],
        )
    ]

    class _Builder:
        async def build(self, organization_id, *, now_utc):
            return digest

    real_get = scheduler_module.get_message_definition

    def _patched(message_type):
        definition = real_get(message_type)
        return dataclasses.replace(definition, build_digest=lambda db: _Builder())

    monkeypatch.setattr(scheduler_module, "get_message_definition", _patched)

    now = datetime.now(tz=ZoneInfo("UTC"))
    await run_due_digests(db_session, now_utc=now)
    await run_due_digests(db_session, now_utc=now + timedelta(minutes=1))
    await run_due_digests(db_session, now_utc=now + timedelta(minutes=2))

    assert whatsapp.sent == ["wa"]
    runs = (
        await db_session.execute(
            select(OrgMessageRun).where(OrgMessageRun.organization_id == sched_org.id)
        )
    ).scalars().all()
    by_channel = {r.channel: r for r in runs}
    assert by_channel[MessageChannel.INTERNAL.value].outcome == RunOutcome.PREPARED.value
    assert by_channel[MessageChannel.WHATSAPP.value].outcome == RunOutcome.SENT.value
    assert by_channel[MessageChannel.DISCORD.value].outcome == RunOutcome.FAILED.value
    assert "render exploded" in (by_channel[MessageChannel.DISCORD.value].error or "")
    clear_dispatchers()


@pytest.mark.asyncio
async def test_purge_old_runs_deletes_only_older_than_90_days(
    db_session: AsyncSession, sched_org: Organization
):
    from app.services.messaging.scheduler import purge_old_runs

    now = datetime.now(tz=ZoneInfo("UTC"))
    for days in (91, 89):
        db_session.add(
            OrgMessageRun(
                organization_id=sched_org.id,
                message_type=MessageType.OPEN_SEAT_DIGEST.value,
                channel=MessageChannel.DISCORD.value,
                run_local_date=(now - timedelta(days=days)).date(),
                window_start=now,
                window_end=now,
                table_ids=[],
                outcome=RunOutcome.SENT.value,
                error=f"{days}d",
                created_at=now - timedelta(days=days),
            )
        )
    await db_session.commit()

    deleted = await purge_old_runs(db_session, now_utc=now)

    assert deleted == 1
    remaining = (
        await db_session.execute(
            select(OrgMessageRun).where(OrgMessageRun.organization_id == sched_org.id)
        )
    ).scalars().all()
    assert [r.error for r in remaining] == ["89d"]


@pytest.mark.asyncio
async def test_purge_keeps_latest_internal_run_per_message_type(
    db_session: AsyncSession, sched_org: Organization
):
    """The newest INTERNAL run anchors the next digest window; purging it
    would make a long-paused schedule re-announce old tables."""
    from app.services.messaging.scheduler import purge_old_runs

    now = datetime.now(tz=ZoneInfo("UTC"))
    for days in (120, 100):
        db_session.add(
            OrgMessageRun(
                organization_id=sched_org.id,
                message_type=MessageType.NEW_TABLES.value,
                channel=MessageChannel.INTERNAL.value,
                run_local_date=(now - timedelta(days=days)).date(),
                window_start=now - timedelta(days=days + 1),
                window_end=now - timedelta(days=days),
                table_ids=[],
                outcome=RunOutcome.PREPARED.value,
                error=f"{days}d",
                created_at=now - timedelta(days=days),
            )
        )
    await db_session.commit()

    await purge_old_runs(db_session, now_utc=now)

    remaining = (
        await db_session.execute(
            select(OrgMessageRun).where(OrgMessageRun.organization_id == sched_org.id)
        )
    ).scalars().all()
    assert [r.error for r in remaining] == ["100d"]
