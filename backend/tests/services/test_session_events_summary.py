"""Session event summary week bucketing."""
from datetime import datetime, timezone
from uuid import UUID

import pytest
from zoneinfo import ZoneInfo

from app.domain.organization.entity import Organization
from app.services.night.session_events import (
    SessionEventLogService,
    iter_days_in_range,
    iter_month_starts_in_range,
    iter_week_starts_in_range,
)


@pytest.mark.asyncio
async def test_summary_without_dates_omits_empty_week_buckets(db_session, test_organization: dict):
    org_id = UUID(test_organization["id"])
    svc = SessionEventLogService(db_session)
    summary = await svc.summary_for_organization(org_id)
    assert summary.daily == []
    assert summary.weekly == []
    assert summary.monthly == []


@pytest.mark.asyncio
async def test_summary_fills_zero_weeks_in_range(db_session, test_organization: dict):
    org_id = UUID(test_organization["id"])
    org = await db_session.get(Organization, org_id)
    assert org is not None

    tz = ZoneInfo(org.timezone or "UTC")
    date_from = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    date_to = datetime(2026, 1, 25, 23, 59, tzinfo=timezone.utc)

    svc = SessionEventLogService(db_session)
    summary = await svc.summary_for_organization(
        org_id, date_from=date_from, date_to=date_to
    )

    expected_days = iter_days_in_range(date_from, date_to, tz)
    expected_weeks = iter_week_starts_in_range(date_from, date_to, tz)
    expected_months = iter_month_starts_in_range(date_from, date_to, tz)
    assert len(summary.daily) == len(expected_days)
    assert len(summary.weekly) == len(expected_weeks)
    assert len(summary.monthly) == len(expected_months)
    assert all(row.signups == 0 for row in summary.daily)
    assert all(row.signups == 0 for row in summary.weekly)
    assert all(row.signups == 0 for row in summary.monthly)


@pytest.mark.asyncio
async def test_summary_long_range_skips_daily_zero_fill(db_session, test_organization: dict):
    org_id = UUID(test_organization["id"])
    date_from = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)
    date_to = datetime(2026, 1, 1, 23, 59, tzinfo=timezone.utc)

    svc = SessionEventLogService(db_session)
    summary = await svc.summary_for_organization(
        org_id, date_from=date_from, date_to=date_to
    )

    span_days = (date_to - date_from).days + 1
    assert span_days > 366
    assert len(summary.daily) < span_days


def test_iter_week_starts_in_range_spans_mondays():
    tz = ZoneInfo("Europe/Amsterdam")
    date_from = datetime(2026, 1, 7, 10, 0, tzinfo=timezone.utc)
    date_to = datetime(2026, 1, 20, 10, 0, tzinfo=timezone.utc)
    weeks = iter_week_starts_in_range(date_from, date_to, tz)
    assert len(weeks) >= 2
    assert all(d.weekday() == 0 for d in weeks)