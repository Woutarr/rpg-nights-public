"""Tests for target date resolution and qualifying tables."""
from datetime import datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import (
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import (
    NightBookingStatus,
    NightOccurrencePlayerVisibility,
    NightOccurrenceStatus,
    NightTableStatus,
    OrganizationMembershipRole,
)
from app.domain.user.entity import User
from app.services.messaging.digest_builder import resolve_target_date
from app.services.messaging.digest_builder import OpenSeatDigestBuilder
from app.services.night_service import NightService


async def _seed_night_stack(db: AsyncSession, org: Organization, gm: User) -> NightTable:
    venue = Venue(organization_id=org.id, name="Venue One")
    db.add(venue)
    await db.flush()
    room = Room(venue_id=venue.id, name="Room 1")
    db.add(room)
    await db.flush()
    room_table = RoomTable(room_id=room.id, label="A1")
    db.add(room_table)
    await db.flush()

    series = NightSeries(
        organization_id=org.id,
        name="Weekly",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency="WEEKLY",
        weekday=2,
    )
    db.add(series)
    await db.flush()

    tz = ZoneInfo(org.timezone)
    starts = datetime.now(tz=ZoneInfo("UTC")) + timedelta(days=2)
    starts = starts.replace(hour=18, minute=0, second=0, microsecond=0)
    occ = NightOccurrence(
        series_id=series.id,
        starts_at=starts,
        ends_at=starts + timedelta(hours=4),
        status=NightOccurrenceStatus.SCHEDULED.value,
        # "now + 2 days" rarely lands on the series weekday; force it bookable so
        # these tests do not depend on which day they run.
        player_visibility=NightOccurrencePlayerVisibility.OPEN.value,
    )
    db.add(occ)
    await db.flush()

    table = NightTable(
        occurrence_id=occ.id,
        room_table_id=room_table.id,
        created_by_user_id=gm.id,
        title="Open RPG",
        language="en",
        max_players=2,
        status=NightTableStatus.PUBLISHED.value,
        last_full_at=datetime.now(tz=ZoneInfo("UTC")) - timedelta(hours=1),
    )
    db.add(table)
    await db.flush()
    return table


@pytest.mark.asyncio
async def test_resolve_target_date_skips_started_tonight(db_session: AsyncSession):
    org = Organization(
        id=uuid4(), name="Org", slug="org-a", is_public=True, timezone="Europe/Amsterdam"
    )
    db_session.add(org)
    await db_session.commit()

    series = NightSeries(
        organization_id=org.id,
        name="Tonight",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency="ONCE",
        occurs_on=datetime.now(tz=ZoneInfo("Europe/Amsterdam")).date(),
    )
    db_session.add(series)
    await db_session.flush()

    tz = ZoneInfo("Europe/Amsterdam")
    started = datetime.now(tz=ZoneInfo("UTC")) - timedelta(hours=1)
    started = started.astimezone(tz).replace(tzinfo=ZoneInfo("UTC"))
    occ_started = NightOccurrence(
        series_id=series.id,
        starts_at=started,
        ends_at=started + timedelta(hours=3),
        status=NightOccurrenceStatus.SCHEDULED.value,
    )
    db_session.add(occ_started)
    await db_session.flush()

    future = datetime.now(tz=ZoneInfo("UTC")) + timedelta(days=3)
    occ_future = NightOccurrence(
        series_id=series.id,
        starts_at=future,
        ends_at=future + timedelta(hours=3),
        status=NightOccurrenceStatus.SCHEDULED.value,
    )
    db_session.add(occ_future)
    await db_session.commit()

    target = await resolve_target_date(
        db_session, org.id, org.timezone, datetime.now(tz=ZoneInfo("UTC"))
    )
    assert target == future.astimezone(tz).date()


@pytest.mark.asyncio
async def test_build_includes_table_that_was_full_and_now_open(
    db_session: AsyncSession,
    test_user: dict,
):
    org = Organization(
        id=uuid4(),
        name="Digest Org",
        slug="digest-org",
        is_public=True,
    )
    db_session.add(org)
    gm = User(
        id=uuid4(),
        email="gm@example.com",
        hashed_password="x",
        full_name="GM",
        is_active=True,
        email_verified=True,
    )
    db_session.add(gm)
    db_session.add(
        OrganizationMembership(
            user_id=gm.id,
            organization_id=org.id,
            role=OrganizationMembershipRole.GM.value,
        )
    )
    await db_session.commit()

    table = await _seed_night_stack(db_session, org, gm)
    player = User(
        id=uuid4(),
        email="p1@example.com",
        hashed_password="x",
        full_name="P1",
        is_active=True,
        email_verified=True,
        birth_date=datetime(1990, 1, 1).date(),
    )
    db_session.add(player)
    await db_session.flush()
    db_session.add(
        NightBooking(
            night_table_id=table.id,
            user_id=player.id,
            status=NightBookingStatus.CONFIRMED.value,
        )
    )
    await db_session.commit()

    builder = OpenSeatDigestBuilder(db_session)
    digest = await builder.build(org.id)
    assert digest.table_count == 1
    assert digest.venue_groups[0].tables[0].confirmed_count == 1


@pytest.mark.asyncio
async def test_sync_last_full_at_on_full_booking(
    db_session: AsyncSession,
):
    org = Organization(id=uuid4(), name="Full Org", slug="full-org", is_public=True)
    db_session.add(org)
    gm = User(
        id=uuid4(),
        email="gm2@example.com",
        hashed_password="x",
        full_name="GM",
        is_active=True,
        email_verified=True,
    )
    db_session.add(gm)
    await db_session.commit()

    table = await _seed_night_stack(db_session, org, gm)
    table.last_full_at = None
    await db_session.commit()

    svc = NightService(db_session)
    for index in range(2):
        user = User(
            id=uuid4(),
            email=f"pl{index}@example.com",
            hashed_password="x",
            full_name=f"P{index}",
            is_active=True,
            email_verified=True,
            birth_date=datetime(1990, 1, 1).date(),
        )
        db_session.add(user)
        await db_session.flush()
        await svc.book_table(table.id, user)

    await db_session.refresh(table)
    assert table.last_full_at is not None