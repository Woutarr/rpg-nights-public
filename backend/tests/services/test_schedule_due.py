"""Tests for message schedule due logic."""
from datetime import datetime, time
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.domain.messaging.entity import OrgMessageSchedule
from app.domain.messaging.enums import MessageType, ScheduleCadence
from app.services.messaging.schedule_due import is_schedule_due


@pytest.mark.asyncio
async def test_weekly_not_due_on_wrong_weekday(db_session):
    schedule = OrgMessageSchedule(
        organization_id=uuid4(),
        message_type=MessageType.AVAILABLE_SESSIONS.value,
        cadence=ScheduleCadence.WEEKLY.value,
        send_weekday=0,
        local_send_time=time(15, 0),
        enabled=True,
    )
    # 2025-06-03 is Tuesday
    now_utc = datetime(2025, 6, 3, 14, 0, tzinfo=ZoneInfo("UTC"))
    due = await is_schedule_due(
        db_session, schedule, now_utc=now_utc, tz_name="UTC"
    )
    assert due is False


@pytest.mark.asyncio
async def test_weekly_due_monday_after_send_time(db_session):
    schedule = OrgMessageSchedule(
        organization_id=uuid4(),
        message_type=MessageType.AVAILABLE_SESSIONS.value,
        cadence=ScheduleCadence.WEEKLY.value,
        send_weekday=0,
        local_send_time=time(15, 0),
        enabled=True,
    )
    # 2025-06-02 is Monday
    now_utc = datetime(2025, 6, 2, 16, 0, tzinfo=ZoneInfo("UTC"))
    due = await is_schedule_due(
        db_session, schedule, now_utc=now_utc, tz_name="UTC"
    )
    assert due is True


def test_digest_has_content_cancellations():
    from app.domain.messaging.enums import MessageType as MT
    from app.services.messaging.digest_types import CancellationLine, OrgMessageDigest
    from app.services.messaging.schedule_due import digest_has_content

    digest = OrgMessageDigest(
        organization_id=uuid4(),
        org_slug="club",
        message_type=MT.CANCELLATIONS,
        cancellations=[
            CancellationLine(kind="occurrence", local_date=datetime.now().date())
        ],
    )
    assert digest_has_content(digest, ["en"]) is True