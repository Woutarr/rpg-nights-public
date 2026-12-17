"""Record admin "Send test" messages in the messaging log."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from app.domain.messaging.entity import OrgMessageRun
from app.domain.messaging.enums import MessageChannel, MessageType, RunOutcome
from app.infrastructure.messaging_repository import MessagingRepository


async def record_test_send(
    repo: MessagingRepository,
    *,
    organization_id: UUID,
    channel: MessageChannel,
    tz_name: str,
    content: str,
    error: str | None,
    now_utc: datetime,
) -> OrgMessageRun:
    """Log a test send; is_test keeps it out of scheduler dedup."""
    return await repo.create_run(
        organization_id=organization_id,
        message_type=MessageType.OPEN_SEAT_DIGEST,
        channel=channel,
        run_local_date=now_utc.astimezone(ZoneInfo(tz_name)).date(),
        window_start=now_utc,
        window_end=now_utc,
        table_ids=[],
        outcome=RunOutcome.SENT.value if error is None else RunOutcome.FAILED.value,
        error=error,
        parts=[content],
        attempts=1,
        parts_sent=1 if error is None else 0,
        is_test=True,
    )
