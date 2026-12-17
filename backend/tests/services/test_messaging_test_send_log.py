"""Admin test sends are written to the messaging log without affecting dedup."""
from datetime import datetime, time
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret
from app.domain.messaging.entity import (
    OrgChannelIntegration,
    OrgDiscordWebhook,
    OrgMessageRun,
)
from app.domain.messaging.enums import MessageChannel, MessageType, RunOutcome
from app.domain.organization.entity import Organization
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.discord_integration_service import (
    DiscordIntegrationService,
)
from app.services.messaging.messaging_service import MessagingService
from app.services.messaging.test_send_log import record_test_send

WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnop"


@pytest.fixture
async def org(db_session: AsyncSession) -> Organization:
    org = Organization(id=uuid4(), name="Log Org", slug="log-org", is_public=True)
    db_session.add(org)
    await db_session.flush()
    return org


def _today(org: Organization, now: datetime):
    return now.astimezone(ZoneInfo(org.timezone)).date()


@pytest.mark.asyncio
async def test_record_test_send_success(db_session: AsyncSession, org: Organization):
    now = datetime.now(tz=ZoneInfo("UTC"))
    run = await record_test_send(
        MessagingRepository(db_session),
        organization_id=org.id,
        channel=MessageChannel.DISCORD,
        tz_name=org.timezone,
        content="hello",
        error=None,
        now_utc=now,
    )
    assert run.is_test is True
    assert run.outcome == RunOutcome.SENT.value
    assert run.parts == ["hello"]
    assert run.parts_sent == 1
    assert run.error is None
    assert run.run_local_date == _today(org, now)


@pytest.mark.asyncio
async def test_record_test_send_failure(db_session: AsyncSession, org: Organization):
    run = await record_test_send(
        MessagingRepository(db_session),
        organization_id=org.id,
        channel=MessageChannel.WHATSAPP,
        tz_name=org.timezone,
        content="hello",
        error="boom",
        now_utc=datetime.now(tz=ZoneInfo("UTC")),
    )
    assert run.outcome == RunOutcome.FAILED.value
    assert run.parts_sent == 0
    assert run.error == "boom"


@pytest.mark.asyncio
async def test_test_run_does_not_block_scheduled_dedup(
    db_session: AsyncSession, org: Organization
):
    now = datetime.now(tz=ZoneInfo("UTC"))
    repo = MessagingRepository(db_session)
    await record_test_send(
        repo,
        organization_id=org.id,
        channel=MessageChannel.DISCORD,
        tz_name=org.timezone,
        content="hello",
        error=None,
        now_utc=now,
    )
    await db_session.flush()
    assert (
        await repo.get_run_for_local_date(
            org.id, MessageType.OPEN_SEAT_DIGEST, MessageChannel.DISCORD, _today(org, now)
        )
        is None
    )
    assert (
        await repo.get_latest_run(
            org.id, MessageType.OPEN_SEAT_DIGEST, channel=MessageChannel.DISCORD
        )
        is None
    )


class _FailingDiscordClient:
    async def send_content(self, webhook_url: str, content: str) -> None:
        raise RuntimeError("Webhook not found (deleted or invalid)")


@pytest.mark.asyncio
async def test_discord_send_test_logs_run(db_session: AsyncSession, org: Organization):
    db_session.add(
        OrgChannelIntegration(
            organization_id=org.id,
            channel=MessageChannel.DISCORD.value,
            enabled=True,
        )
    )
    db_session.add(
        OrgDiscordWebhook(
            organization_id=org.id,
            label="general",
            secret_encrypted=encrypt_secret(WEBHOOK),
        )
    )
    await db_session.commit()

    service = DiscordIntegrationService(db_session)
    service._client = _FailingDiscordClient()
    result = await service.send_test(org.id, MessagingService(db_session))
    assert result.ok is False

    runs = (
        await db_session.execute(
            select(OrgMessageRun).where(OrgMessageRun.organization_id == org.id)
        )
    ).scalars().all()
    assert len(runs) == 1
    run = runs[0]
    assert run.is_test is True
    assert run.channel == MessageChannel.DISCORD.value
    assert run.outcome == RunOutcome.FAILED.value
    assert "Webhook not found" in run.error
    assert run.parts[0].startswith("[Test] ")
    assert WEBHOOK not in run.parts[0]


class _DownSidecar:
    async def send_message(self, org_id: str, *, jid: str, text: str) -> None:
        import httpx

        raise httpx.ConnectError("sidecar unreachable")


@pytest.mark.asyncio
async def test_whatsapp_send_test_logs_run_when_sidecar_is_down(
    db_session: AsyncSession, org: Organization
):
    from app.domain.messaging.enums import IntegrationStatus
    from app.services.messaging.whatsapp_integration_service import (
        WhatsAppIntegrationService,
    )

    db_session.add(
        OrgChannelIntegration(
            organization_id=org.id,
            channel=MessageChannel.WHATSAPP.value,
            enabled=True,
            secret_encrypted=encrypt_secret("session"),
            status=IntegrationStatus.CONNECTED.value,
            config={"group_jid": "123@g.us"},
        )
    )
    await db_session.commit()

    service = WhatsAppIntegrationService(db_session, sidecar=_DownSidecar())
    result = await service.send_test(org.id, MessagingService(db_session))
    assert result.ok is False

    run = (
        await db_session.execute(
            select(OrgMessageRun).where(OrgMessageRun.organization_id == org.id)
        )
    ).scalar_one()
    assert run.is_test is True
    assert run.outcome == RunOutcome.FAILED.value
    assert "sidecar unreachable" in run.error
