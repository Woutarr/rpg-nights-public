"""Scheduler tests for WhatsApp can_send skip."""
from datetime import date, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret
from app.domain.messaging.entity import OrgChannelIntegration, OrgMessageRun
from app.domain.messaging.enums import IntegrationStatus, MessageChannel, MessageType, RunOutcome
from app.domain.organization.entity import Organization
from app.services.messaging.digest_types import OpenSeatDigest
from app.services.messaging.dispatch import clear_dispatchers, register_dispatcher
from app.services.messaging.scheduler import _dispatch_channels_for_org
from app.services.messaging.whatsapp.dispatcher import WhatsAppDispatcher
from app.infrastructure.messaging_repository import MessagingRepository


@pytest.mark.asyncio
async def test_whatsapp_skipped_when_needs_attention(db_session: AsyncSession):
    clear_dispatchers()
    register_dispatcher(WhatsAppDispatcher())

    org = Organization(id=uuid4(), name="WA", slug="wa-org", is_public=True)
    db_session.add(org)
    await db_session.flush()

    integration = OrgChannelIntegration(
        organization_id=org.id,
        channel=MessageChannel.WHATSAPP.value,
        enabled=True,
        secret_encrypted=encrypt_secret('{"me":{}}'),
        status=IntegrationStatus.NEEDS_ATTENTION.value,
        config={"group_jid": "g@g.us"},
    )
    db_session.add(integration)
    await db_session.commit()

    now = datetime.now(tz=ZoneInfo("UTC"))
    digest = OpenSeatDigest(
        organization_id=org.id,
        org_slug="wa-org",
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
        digest=digest,
        languages=["en"],
        allowed_channels={MessageChannel.WHATSAPP.value},
        table_ids=["t"],
        run_local_date=date.today(),
        window_start=now,
        window_end=now,
        now_utc=now,
    )
    result = await db_session.execute(
        __import__("sqlalchemy").select(OrgMessageRun).where(
            OrgMessageRun.outcome == RunOutcome.SKIPPED_CHANNEL.value
        )
    )
    run = result.scalar_one()
    assert "attention" in (run.error or "").lower()
    clear_dispatchers()