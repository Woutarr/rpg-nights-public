"""API tests for the organisation messaging log (GET /messaging/runs)."""
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domain.messaging.entity import OrgMessageRun
from app.domain.messaging.enums import MessageChannel, MessageType, RunOutcome
from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.domain.user.entity import User
from app.main import app


async def _seed_run(
    db: AsyncSession,
    org_id: str,
    *,
    channel: MessageChannel,
    outcome: RunOutcome = RunOutcome.SENT,
    minutes_ago: int = 0,
    parts: list[str] | None = None,
    is_test: bool = False,
) -> OrgMessageRun:
    now = datetime.now(tz=ZoneInfo("UTC"))
    run = OrgMessageRun(
        organization_id=UUID(org_id),
        message_type=MessageType.NEW_TABLES.value,
        channel=channel.value,
        run_local_date=date.today(),
        window_start=now - timedelta(hours=1),
        window_end=now,
        table_ids=[],
        outcome=outcome.value,
        parts=parts,
        is_test=is_test,
        created_at=now - timedelta(minutes=minutes_ago),
    )
    db.add(run)
    await db.commit()
    return run


def _url(org_id: str) -> str:
    return f"/api/v1/organizations/{org_id}/messaging/runs"


@pytest.mark.asyncio
async def test_log_excludes_internal_by_default(
    org_admin_client: AsyncClient, db_session: AsyncSession, test_organization: dict
):
    org = await db_session.get(Organization, UUID(test_organization["id"]))
    org.timezone = "Europe/Amsterdam"
    await db_session.commit()
    await _seed_run(db_session, test_organization["id"], channel=MessageChannel.INTERNAL)
    await _seed_run(db_session, test_organization["id"], channel=MessageChannel.DISCORD)
    response = await org_admin_client.get(_url(test_organization["id"]))
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["channel"] for item in body["items"]] == ["DISCORD"]
    assert body["organization_timezone"] == "Europe/Amsterdam"


@pytest.mark.asyncio
async def test_log_filters_by_channel_and_outcome(
    org_admin_client: AsyncClient, db_session: AsyncSession, test_organization: dict
):
    org_id = test_organization["id"]
    await _seed_run(db_session, org_id, channel=MessageChannel.WHATSAPP)
    await _seed_run(
        db_session, org_id, channel=MessageChannel.DISCORD, outcome=RunOutcome.FAILED
    )
    await _seed_run(db_session, org_id, channel=MessageChannel.DISCORD)
    response = await org_admin_client.get(
        _url(org_id), params={"channel": "DISCORD", "outcome": "FAILED"}
    )
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["outcome"] == "FAILED"


@pytest.mark.asyncio
async def test_log_paging(
    org_admin_client: AsyncClient, db_session: AsyncSession, test_organization: dict
):
    org_id = test_organization["id"]
    for minutes in (3, 2, 1):
        await _seed_run(
            db_session, org_id, channel=MessageChannel.DISCORD, minutes_ago=minutes
        )
    response = await org_admin_client.get(
        _url(org_id), params={"limit": 2, "offset": 2}
    )
    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 1


@pytest.mark.asyncio
async def test_log_returns_parts_and_is_test(
    org_admin_client: AsyncClient, db_session: AsyncSession, test_organization: dict
):
    await _seed_run(
        db_session,
        test_organization["id"],
        channel=MessageChannel.TELEGRAM,
        parts=["text"],
        is_test=True,
    )
    item = (await org_admin_client.get(_url(test_organization["id"]))).json()["items"][0]
    assert item["parts"] == ["text"]
    assert item["is_test"] is True
    assert item["parts_sent"] == 0
    assert item["attempts"] == 0
    assert item["next_attempt_at"] is None


@pytest.mark.asyncio
async def test_log_forbidden_for_other_org_admin(
    org_admin_client: AsyncClient, db_session: AsyncSession
):
    other = Organization(id=uuid4(), name="Other", slug="other-log-org", is_public=True)
    db_session.add(other)
    await db_session.commit()
    response = await org_admin_client.get(_url(str(other.id)))
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_log_forbidden_for_member(
    db_session: AsyncSession, test_organization: dict
):
    member = User(
        id=uuid4(),
        email="member-log@example.com",
        hashed_password="x",
        full_name="Member",
        global_role=GlobalRole.USER,
        is_active=True,
        email_verified=True,
    )
    db_session.add(member)
    await db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=member.id,
            organization_id=UUID(test_organization["id"]),
            role=OrganizationMembershipRole.MEMBER.value,
        )
    )
    await db_session.commit()

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": str(member.id)},
    ) as client:
        response = await client.get(_url(test_organization["id"]))
    app.dependency_overrides.clear()
    assert response.status_code == 403
