"""Scheduler tests for Telegram dispatch."""
from datetime import date, datetime, time
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret
from app.domain.messaging.entity import (
    OrgChannelIntegration,
    OrgMessageRun,
    OrgMessageSchedule,
    OrgTelegramChat,
)
from app.domain.messaging.enums import MessageChannel, MessageType, RunOutcome
from app.domain.organization.entity import Organization
from app.services.messaging.digest_types import OpenSeatDigest
from tests.services.test_digest_renderer import _sample_digest
from app.services.messaging.dispatch import clear_dispatchers, register_dispatcher
from app.services.messaging.scheduler import _dispatch_channels_for_org
from app.services.messaging.telegram.dispatcher import TelegramDispatcher
from app.infrastructure.messaging_repository import MessagingRepository

TOKEN = "123456789:ABCDEFghijklmnop"


class _FakeTelegramDispatcher(TelegramDispatcher):
    def __init__(self) -> None:
        super().__init__(client=_FakeClient())
        self.sent: list[str] = []

    async def send_part(self, integration, text, *, target=None) -> None:
        self.sent.append(text)


class _FakeClient:
    async def send_message(self, token: str, chat_id: str, text: str) -> None:
        pass


@pytest.mark.asyncio
async def test_telegram_skipped_when_chat_not_configured(db_session: AsyncSession):
    clear_dispatchers()
    register_dispatcher(_FakeTelegramDispatcher())

    org = Organization(id=uuid4(), name="TG", slug="tg-org", is_public=True)
    db_session.add(org)
    await db_session.flush()

    integration = OrgChannelIntegration(
        organization_id=org.id,
        channel=MessageChannel.TELEGRAM.value,
        enabled=True,
        secret_encrypted=encrypt_secret(TOKEN),
    )
    schedule = OrgMessageSchedule(
        organization_id=org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        enabled=True,
        languages=["en"],
        channels=[MessageChannel.TELEGRAM.value],
        local_send_time=time(0, 0),
        telegram_chat_id=None,
    )
    db_session.add_all([integration, schedule])
    await db_session.commit()

    now = datetime.now(tz=ZoneInfo("UTC"))
    digest = OpenSeatDigest(
        organization_id=org.id,
        org_slug="tg-org",
        target_date=None,
        venue_groups=[],
        window_start=now,
        window_end=now,
    )
    repo = MessagingRepository(db_session)
    await _dispatch_channels_for_org(
        repo=repo,
        organization_id=org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST,
        schedule=schedule,
        digest=digest,
        languages=["en"],
        allowed_channels={MessageChannel.TELEGRAM.value},
        table_ids=["t"],
        run_local_date=date.today(),
        window_start=now,
        window_end=now,
        now_utc=now,
    )
    result = await db_session.execute(
        select(OrgMessageRun).where(
            OrgMessageRun.outcome == RunOutcome.SKIPPED_CHANNEL.value
        )
    )
    run = result.scalar_one()
    assert run.error == "destination not configured"
    clear_dispatchers()


@pytest.mark.asyncio
async def test_telegram_sends_when_chat_configured(db_session: AsyncSession):
    clear_dispatchers()
    fake = _FakeTelegramDispatcher()
    register_dispatcher(fake)

    org = Organization(id=uuid4(), name="TG2", slug="tg-org-2", is_public=True)
    db_session.add(org)
    await db_session.flush()

    chat = OrgTelegramChat(
        organization_id=org.id,
        label="Main",
        chat_id="-100999",
    )
    db_session.add(chat)
    await db_session.flush()

    integration = OrgChannelIntegration(
        organization_id=org.id,
        channel=MessageChannel.TELEGRAM.value,
        enabled=True,
        secret_encrypted=encrypt_secret(TOKEN),
    )
    schedule = OrgMessageSchedule(
        organization_id=org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST.value,
        enabled=True,
        languages=["en"],
        channels=[MessageChannel.TELEGRAM.value],
        local_send_time=time(0, 0),
        telegram_chat_id=chat.id,
    )
    db_session.add_all([integration, schedule])
    await db_session.commit()

    now = datetime.now(tz=ZoneInfo("UTC"))
    digest = _sample_digest()
    digest.organization_id = org.id
    digest.org_slug = "tg-org-2"
    digest.window_start = now
    digest.window_end = now
    table_ids = [str(digest.venue_groups[0].tables[0].table_id)]
    repo = MessagingRepository(db_session)
    await _dispatch_channels_for_org(
        repo=repo,
        organization_id=org.id,
        message_type=MessageType.OPEN_SEAT_DIGEST,
        schedule=schedule,
        digest=digest,
        languages=["en"],
        allowed_channels={MessageChannel.TELEGRAM.value},
        table_ids=table_ids,
        run_local_date=date.today(),
        window_start=now,
        window_end=now,
        now_utc=now,
    )
    assert fake.sent
    result = await db_session.execute(
        select(OrgMessageRun).where(OrgMessageRun.channel == MessageChannel.TELEGRAM.value)
    )
    run = result.scalar_one()
    assert run.outcome == RunOutcome.SENT.value
    clear_dispatchers()