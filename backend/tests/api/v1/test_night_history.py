"""Session history API and service tests."""
from datetime import datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import (
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
)
from app.domain.night.schemas import NightTableCreate
from app.domain.shared.entity import (
    NightBookingStatus,
    NightOccurrenceStatus,
    NightSeriesFrequency,
    NightTableStatus,
)
from app.domain.user.entity import User
from app.services.night.history import NightHistoryService
from app.services.night_service import NightService


async def _make_past_table(
    db_session: AsyncSession,
    night_stack: dict,
    *,
    host_id: str,
    title: str = "Past session",
    table_status: str = NightTableStatus.COMPLETED.value,
    occurrence_status: str = NightOccurrenceStatus.SCHEDULED.value,
    days_ago: int = 7,
) -> NightTable:
    service = NightService(db_session)
    gm = await db_session.get(User, UUID(host_id))
    tz = ZoneInfo("Europe/Amsterdam")
    past_start = datetime.now(tz=ZoneInfo("UTC")) - timedelta(days=days_ago)
    past_start = past_start.replace(hour=19, minute=0, second=0, microsecond=0)
    past_end = past_start + timedelta(hours=4)

    occ = NightOccurrence(
        id=uuid4(),
        series_id=UUID(night_stack["series_id"]),
        starts_at=past_start,
        ends_at=past_end,
        status=occurrence_status,
    )
    db_session.add(occ)
    await db_session.flush()

    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occ.id,
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title=title,
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=past_start - timedelta(days=2),
    )
    table.status = table_status
    db_session.add(table)
    await db_session.commit()
    await db_session.refresh(table)
    return table


def _confirm_booking(
    db_session: AsyncSession, table_id: UUID, user_id: UUID, *, paid: bool = False
) -> NightBooking:
    booking = NightBooking(
        night_table_id=table_id,
        user_id=user_id,
        status=NightBookingStatus.CONFIRMED.value,
        paid=paid,
    )
    db_session.add(booking)
    return booking


@pytest.mark.asyncio
async def test_history_excludes_future_and_cancelled(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    history = NightHistoryService(db_session)
    gm = await db_session.get(User, UUID(test_user["id"]))
    from tests.api.v1.test_night import _as_gm

    await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    past = await _make_past_table(db_session, night_stack, host_id=test_user["id"])
    await _make_past_table(
        db_session,
        night_stack,
        host_id=test_user["id"],
        title="Cancelled",
        table_status=NightTableStatus.CANCELLED.value,
        days_ago=8,
    )
    items, total = await history.list_hosted(gm, skip=0, limit=50)
    assert total == 1
    assert items[0].id == past.id


@pytest.mark.asyncio
async def test_played_history_confirmed_only(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    from tests.api.v1.test_night import _as_gm

    await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await _make_past_table(db_session, night_stack, host_id=test_user["id"])
    player = await db_session.get(User, UUID(second_test_user["id"]))
    _confirm_booking(db_session, table.id, player.id)
    await db_session.commit()

    waitlist_table = await _make_past_table(
        db_session,
        night_stack,
        host_id=test_user["id"],
        title="Waitlist only",
        days_ago=6,
    )
    db_session.add(
        NightBooking(
            night_table_id=waitlist_table.id,
            user_id=player.id,
            status=NightBookingStatus.WAITING_LIST.value,
        )
    )
    await db_session.commit()

    history = NightHistoryService(db_session)
    items, total = await history.list_played(player, skip=0, limit=50)
    assert total == 1
    assert items[0].id == table.id


@pytest.mark.asyncio
async def test_detail_access_and_paid_visibility(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    third_test_user: dict,
    test_org_admin: dict,
):
    from tests.api.v1.test_night import _as_gm

    await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await _make_past_table(db_session, night_stack, host_id=test_user["id"])
    player = await db_session.get(User, UUID(second_test_user["id"]))
    outsider = await db_session.get(User, UUID(third_test_user["id"]))
    admin = await db_session.get(User, UUID(test_org_admin["id"]))
    host = await db_session.get(User, UUID(test_user["id"]))

    _confirm_booking(db_session, table.id, player.id, paid=True)
    await db_session.commit()

    history = NightHistoryService(db_session)
    player_detail = await history.get_detail(table.id, player)
    assert all(p.paid is None for p in player_detail.confirmed_players)

    host_detail = await history.get_detail(table.id, host)
    assert host_detail.confirmed_players[0].paid is True

    admin_detail = await history.get_detail(table.id, admin)
    assert admin_detail.confirmed_players[0].paid is True

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        await history.get_detail(table.id, outsider)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_admin_history_scoped_to_org(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    test_organization: dict,
    test_org_admin: dict,
):
    from app.domain.organization.entity import Organization
    from app.domain.organization.entity import OrganizationMembership
    from app.domain.shared.entity import OrganizationMembershipRole
    from tests.api.v1.test_night import _as_gm

    await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    other_org = Organization(
        id=uuid4(),
        name="Other",
        slug="other-hist",
        contact_email="o@example.com",
        is_public=True,
    )
    db_session.add(other_org)
    await db_session.flush()
    other_admin = User(
        id=uuid4(),
        email="otheradmin@example.com",
        hashed_password="x",
        full_name="Other Admin",
        is_active=True,
        email_verified=True,
    )
    db_session.add(other_admin)
    await db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=other_admin.id,
            organization_id=other_org.id,
            role=OrganizationMembershipRole.ADMIN.value,
        )
    )
    other_series = NightSeries(
        id=uuid4(),
        organization_id=other_org.id,
        name="Other nights",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=2,
        open_weeks=4,
    )
    db_session.add(other_series)
    await db_session.commit()

    await _make_past_table(db_session, night_stack, host_id=test_user["id"])
    admin = await db_session.get(User, UUID(test_org_admin["id"]))
    history = NightHistoryService(db_session)
    items, total = await history.list_admin(admin)
    assert total >= 1
    assert all(str(i.organization_id) == test_organization["id"] for i in items)

    other_items, other_total = await history.list_admin(other_admin)
    assert other_total == 0
    assert other_items == []


@pytest.mark.asyncio
async def test_history_api_played_pagination(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    from tests.api.v1.test_night import _as_gm

    await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    player = await db_session.get(User, UUID(second_test_user["id"]))
    for day in (10, 11, 12):
        table = await _make_past_table(
            db_session,
            night_stack,
            host_id=test_user["id"],
            title=f"Game {day}",
            days_ago=day,
        )
        _confirm_booking(db_session, table.id, player.id)
    await db_session.commit()

    async def override_get_db():
        yield db_session

    from app.core.database import get_db
    from app.main import app

    app.dependency_overrides[get_db] = override_get_db
    try:
        from httpx import ASGITransport

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"X-User-ID": second_test_user["id"]},
        ) as ac:
            first = await ac.get("/api/v1/nights/history/played?limit=2")
            assert first.status_code == 200
            body = first.json()
            assert body["total"] == 3
            assert len(body["items"]) == 2
            second = await ac.get("/api/v1/nights/history/played?skip=2&limit=2")
            assert len(second.json()["items"]) == 1
    finally:
        app.dependency_overrides.clear()