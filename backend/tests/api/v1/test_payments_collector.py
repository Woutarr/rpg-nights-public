"""Payment collector API and membership flag."""
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select

from app.domain.media.entity import AuditLog
from app.domain.organization.entity import OrganizationMembership
from app.domain.shared.entity import OrganizationMembershipRole
from app.domain.user.entity import User
from app.services.night.payments import local_day_utc_bounds, occurrence_local_date
from app.services.night_service import NightService
from app.domain.night.schemas import NightTableCreate


async def _collector_user(
    db_session: AsyncSession,
    organization_id: str,
    *,
    can_collect: bool,
) -> User:
    user = User(
        id=uuid4(),
        email=f"collector-{uuid4().hex[:8]}@example.com",
        hashed_password="x",
        full_name="Collector",
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=user.id,
            organization_id=UUID(organization_id),
            role=OrganizationMembershipRole.GM.value,
            can_collect_payments=can_collect,
        )
    )
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_membership_can_collect_payments_default_false(
    db_session: AsyncSession, test_organization: dict, test_org_admin: dict, org_admin_client: AsyncClient
):
    gm = await _collector_user(
        db_session, test_organization["id"], can_collect=False
    )
    response = await org_admin_client.get(
        f"/api/v1/organizations/{test_organization['id']}/members"
    )
    assert response.status_code == 200
    row = next(r for r in response.json() if r["user_id"] == str(gm.id))
    assert row["can_collect_payments"] is False

    patch = await org_admin_client.patch(
        f"/api/v1/organizations/{test_organization['id']}/members/{gm.id}",
        json={"can_collect_payments": True},
    )
    assert patch.status_code == 200
    assert patch.json()["can_collect_payments"] is True


@pytest.mark.asyncio
async def test_org_admin_can_list_payments_without_flag(
    db_session: AsyncSession,
    night_stack: dict,
    test_organizer: dict,
    org_admin_client: AsyncClient,
):
    resp = await org_admin_client.get(
        "/api/v1/nights/payments",
        params={"organization_id": night_stack["organization_id"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["organization_id"] == night_stack["organization_id"]
    assert "date" in body
    assert "dates" in body
    assert isinstance(body["dates"], list)


@pytest.mark.asyncio
async def test_gm_without_flag_forbidden(
    db_session: AsyncSession,
    night_stack: dict,
    client: AsyncClient,
):
    gm = await _collector_user(
        db_session, night_stack["organization_id"], can_collect=False
    )
    client.headers["X-User-ID"] = str(gm.id)
    resp = await client.get(
        "/api/v1/nights/payments",
        params={"organization_id": night_stack["organization_id"]},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_collector_marks_player_paid(
    db_session: AsyncSession,
    night_stack: dict,
    second_test_user: dict,
    client: AsyncClient,
):
    service = NightService(db_session)
    gm_host = await _collector_user(
        db_session, night_stack["organization_id"], can_collect=True
    )
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="Collector Table",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm_host,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    client.headers["X-User-ID"] = str(gm_host.id)
    list_resp = await client.get(
        "/api/v1/nights/payments",
        params={"organization_id": night_stack["organization_id"]},
    )
    assert list_resp.status_code == 200
    local_date = date.fromisoformat(list_resp.json()["date"])
    start_bound, end_bound = local_day_utc_bounds(local_date, "Europe/Amsterdam")
    occ_start = start.astimezone(ZoneInfo("UTC"))
    assert start_bound <= occ_start <= end_bound

    pay_resp = await client.post(
        f"/api/v1/nights/payments/tables/{table.id}",
        json={"payments": [{"booking_id": str(booking.id), "paid": True}]},
    )
    assert pay_resp.status_code == 200
    assert pay_resp.json()["paid_count"] == 1
    assert pay_resp.json()["players"][0]["paid"] is True

    audits = (
        await db_session.execute(
            select(AuditLog).where(
                AuditLog.action == "PAYMENT",
                AuditLog.entity_id == booking.id,
            )
        )
    ).scalars().all()
    assert len(audits) == 1
    assert audits[0].new_data["paid"] is True
    assert audits[0].user_id == gm_host.id


@pytest.mark.asyncio
async def test_collector_set_table_paid(
    db_session: AsyncSession,
    night_stack: dict,
    second_test_user: dict,
    third_test_user: dict,
    client: AsyncClient,
):
    service = NightService(db_session)
    collector = await _collector_user(
        db_session, night_stack["organization_id"], can_collect=True
    )
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Pathfinder",
            title="Bulk Paid",
            language="en",
            max_players=4,
            publish=True,
        ),
        collector,
        now_utc=now_utc,
    )
    for uid in (second_test_user["id"], third_test_user["id"]):
        user = await db_session.get(User, UUID(uid))
        await service.book_table(table.id, user)

    client.headers["X-User-ID"] = str(collector.id)
    list_resp = await client.get(
        "/api/v1/nights/payments",
        params={"organization_id": night_stack["organization_id"]},
    )
    session = next(
        s
        for s in list_resp.json()["sessions"]
        if s["night_table_id"] == str(table.id)
    )
    payments = [
        {"booking_id": p["booking_id"], "paid": True} for p in session["players"]
    ]
    pay_resp = await client.post(
        f"/api/v1/nights/payments/tables/{table.id}",
        json={"payments": payments},
    )
    assert pay_resp.status_code == 200
    assert pay_resp.json()["paid_count"] == 2
    assert all(p["paid"] for p in pay_resp.json()["players"])


@pytest.mark.asyncio
async def test_collector_marks_paid_on_draft_table_without_status_change(
    db_session: AsyncSession,
    night_stack: dict,
    second_test_user: dict,
    client: AsyncClient,
):
    from app.domain.shared.entity import NightTableStatus

    service = NightService(db_session)
    collector = await _collector_user(
        db_session, night_stack["organization_id"], can_collect=True
    )
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Draft Pay",
            title="Draft session",
            language="en",
            max_players=4,
            publish=True,
        ),
        collector,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)
    table.status = NightTableStatus.DRAFT.value
    await db_session.commit()

    client.headers["X-User-ID"] = str(collector.id)
    pay_resp = await client.post(
        f"/api/v1/nights/payments/tables/{table.id}",
        json={"payments": [{"booking_id": str(booking.id), "paid": True}]},
    )
    assert pay_resp.status_code == 200
    body = pay_resp.json()
    assert body["paid_count"] == 1
    assert body["players"][0]["paid"] is True
    assert body["status"] == NightTableStatus.DRAFT.value


@pytest.mark.asyncio
async def test_collector_cannot_access_payment_log(
    db_session: AsyncSession,
    night_stack: dict,
    client: AsyncClient,
):
    collector = await _collector_user(
        db_session, night_stack["organization_id"], can_collect=True
    )
    client.headers["X-User-ID"] = str(collector.id)
    resp = await client.get(
        "/api/v1/nights/admin/payment-log",
        params={"organization_id": night_stack["organization_id"]},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_org_admin_payment_log_after_mark_paid(
    db_session: AsyncSession,
    night_stack: dict,
    second_test_user: dict,
    org_admin_client: AsyncClient,
    client: AsyncClient,
):
    service = NightService(db_session)
    collector = await _collector_user(
        db_session, night_stack["organization_id"], can_collect=True
    )
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Log Test",
            title="Audit Table",
            language="en",
            max_players=4,
            publish=True,
        ),
        collector,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    client.headers["X-User-ID"] = str(collector.id)
    pay = await client.post(
        f"/api/v1/nights/payments/tables/{table.id}",
        json={"payments": [{"booking_id": str(booking.id), "paid": True}]},
    )
    assert pay.status_code == 200

    log_resp = await org_admin_client.get(
        "/api/v1/nights/admin/payment-log",
        params={"organization_id": night_stack["organization_id"]},
    )
    assert log_resp.status_code == 200
    body = log_resp.json()
    assert body["total"] >= 1
    row = next(r for r in body["items"] if r["booking_id"] == str(booking.id))
    assert row["paid"] is True
    assert row["table_title"] == "Audit Table"

    csv_resp = await org_admin_client.get(
        "/api/v1/nights/admin/payment-log",
        params={
            "organization_id": night_stack["organization_id"],
            "format": "csv",
        },
    )
    assert csv_resp.status_code == 200
    assert csv_resp.headers["content-type"].startswith("text/csv")
    assert b"booking_id" in csv_resp.content
    assert str(booking.id).encode() in csv_resp.content


def test_occurrence_local_date_respects_org_timezone():
    utc = datetime(2026, 3, 15, 22, 30, tzinfo=ZoneInfo("UTC"))
    assert occurrence_local_date(utc, "Europe/Amsterdam").isoformat() == "2026-03-15"
    assert occurrence_local_date(utc, "America/New_York").isoformat() == "2026-03-15"
    late_utc = datetime(2026, 3, 15, 23, 30, tzinfo=ZoneInfo("UTC"))
    assert occurrence_local_date(late_utc, "Europe/Amsterdam").isoformat() == "2026-03-16"