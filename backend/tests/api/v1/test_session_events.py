"""Org admin session event log API."""
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import AuditLog
from app.domain.night.schemas import NightTableCloseRequest, NightTableCreate
from app.domain.night.entity import NightBooking
from app.domain.user.entity import User
from app.services.night_service import NightService

from tests.api.v1.test_night import _as_gm


@pytest.mark.asyncio
async def test_booking_writes_confirmed_audit_and_list_api(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    org_admin_client: AsyncClient,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Event Log Game",
            title="Audit signup table",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, player)

    logs = (
        await db_session.execute(
            select(AuditLog).where(
                AuditLog.organization_id == UUID(night_stack["organization_id"]),
                AuditLog.action == "booking.confirmed",
            )
        )
    ).scalars().all()
    assert any(log.entity_id for log in logs)

    resp = await org_admin_client.get(
        "/api/v1/nights/admin/session-events",
        params={"organization_id": night_stack["organization_id"], "limit": 20},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    assert any(item["action"] == "booking.confirmed" for item in body["items"])


@pytest.mark.asyncio
async def test_no_show_payment_writes_booking_no_show_audit(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    org_admin_client: AsyncClient,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="No Show Game",
            title="No-show audit table",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    admin = await db_session.get(User, UUID(test_user["id"]))
    await service.update_table_payments(
        table.id,
        admin,
        NightTableCloseRequest(
            payments=[
                {
                    "booking_id": booking.id,
                    "paid": False,
                    "no_show": True,
                }
            ]
        ),
    )

    refreshed = await db_session.get(NightBooking, booking.id)
    assert refreshed.paid is False
    assert refreshed.no_show is True

    logs = (
        await db_session.execute(
            select(AuditLog).where(
                AuditLog.action == "booking.no_show",
                AuditLog.entity_id == booking.id,
            )
        )
    ).scalars().all()
    assert len(logs) == 1

    summary = await org_admin_client.get(
        "/api/v1/nights/admin/session-events/summary",
        params={
            "organization_id": night_stack["organization_id"],
            "date_from": (datetime.now(tz=ZoneInfo("UTC")) - timedelta(days=1)).isoformat(),
            "date_to": (datetime.now(tz=ZoneInfo("UTC")) + timedelta(days=1)).isoformat(),
        },
    )
    assert summary.status_code == 200
    assert summary.json()["totals"]["no_shows"] >= 1