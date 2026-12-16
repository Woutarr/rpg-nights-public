"""Integration tests for club nights."""
from datetime import date, datetime, time, timedelta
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
    Room,
    RoomTable,
    Venue,
)
from app.domain.night.schemas import NightSeriesCreate, NightTableCreate
from app.domain.organization.entity import Organization
from app.domain.shared.entity import (
    GlobalRole,
    NightBookingStatus,
    NightCancelCause,
    NightOccurrenceStatus,
    NightSeriesFrequency,
    NightTableStatus,
)
from app.domain.user.entity import User
from app.services.night_service import NightService


async def _as_gm(
    db_session: AsyncSession,
    user_id: str,
    organization_id: str | None = None,
) -> User:
    from app.domain.organization.entity import OrganizationMembership
    from app.domain.shared.entity import OrganizationMembershipRole

    user = await db_session.get(User, UUID(user_id))
    user.global_role = GlobalRole.USER
    await db_session.flush()
    if organization_id:
        from sqlalchemy import select

        existing = await db_session.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.organization_id == UUID(organization_id),
            )
        )
        if existing.scalar_one_or_none() is None:
            db_session.add(
                OrganizationMembership(
                    user_id=user.id,
                    organization_id=UUID(organization_id),
                    role=OrganizationMembershipRole.GM.value,
                )
            )
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _member_viewer(
    db_session: AsyncSession,
    organization_id: UUID | str,
    user_id: UUID | str | None = None,
) -> User:
    """A user with an org MEMBER membership: club nights are only listed for members."""
    from sqlalchemy import select

    from app.domain.organization.entity import OrganizationMembership
    from app.domain.shared.entity import OrganizationMembershipRole

    org_uuid = UUID(str(organization_id))
    if user_id is None:
        user = User(
            id=uuid4(),
            email=f"member-{uuid4().hex[:8]}@example.com",
            hashed_password="hashed_test_password",
            full_name="Member Viewer",
            global_role=GlobalRole.USER,
            is_active=True,
            email_verified=True,
        )
        db_session.add(user)
        await db_session.flush()
    else:
        user = await db_session.get(User, UUID(str(user_id)))
    existing = await db_session.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.organization_id == org_uuid,
        )
    )
    if existing.scalar_one_or_none() is None:
        db_session.add(
            OrganizationMembership(
                user_id=user.id,
                organization_id=org_uuid,
                role=OrganizationMembershipRole.MEMBER.value,
            )
        )
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_game_system_get_or_create_dedupes(db_session: AsyncSession):
    service = NightService(db_session)
    from app.domain.night.schemas import GameSystemCreate

    a = await service.get_or_create_game_system(GameSystemCreate(name="D&D 5e"))
    b = await service.get_or_create_game_system(GameSystemCreate(name="d and d 5e"))
    assert a.id == b.id


@pytest.mark.asyncio
async def test_merge_game_systems(db_session: AsyncSession, night_stack: dict):
    service = NightService(db_session)
    from app.domain.night.schemas import GameSystemCreate, GameSystemMergeRequest

    source = await service.get_or_create_game_system(GameSystemCreate(name="Temp RPG"))
    target = await service.get_or_create_game_system(GameSystemCreate(name="Target RPG"))
    merged = await service.merge_game_systems(
        GameSystemMergeRequest(source_id=source.id, target_id=target.id)
    )
    assert merged.id == target.id
    resolved = await service.get_or_create_game_system(
        GameSystemCreate(name=source.name)
    )
    assert resolved.id == target.id


@pytest.mark.asyncio
async def test_proposal_allowed_until_night_starts(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    user = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_late = start - timedelta(hours=1)
    payload = NightTableCreate(
        occurrence_id=UUID(night_stack["occurrence_id"]),
        room_table_id=UUID(night_stack["room_table_id"]),
        game_system_name="Call of Cthulhu",
        title="Horror One-shot",
        language="en",
        max_players=5,
        publish=True,
    )
    table = await service.suggest_table(
        payload, user, now_utc=now_late.astimezone(ZoneInfo("UTC"))
    )
    assert table.id is not None


@pytest.mark.asyncio
async def test_night_table_min_players_exceeds_max_rejected():
    with pytest.raises(ValueError, match="min_players cannot exceed max_players"):
        NightTableCreate(
            title="Bad range",
            min_players=6,
            max_players=4,
            publish=False,
        )


@pytest.mark.asyncio
async def test_same_room_table_same_occurrence_conflicts(
    db_session: AsyncSession, night_stack: dict, test_user: dict, second_test_user: dict
):
    service = NightService(db_session)
    user1 = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    user2 = await _as_gm(db_session, second_test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    base = dict(
        occurrence_id=UUID(night_stack["occurrence_id"]),
        room_table_id=UUID(night_stack["room_table_id"]),
        game_system_name="Savage Worlds",
        title="Table",
        language="en",
        max_players=5,
        publish=True,
    )
    await service.suggest_table(NightTableCreate(**base), user1, now_utc=now_utc)
    with pytest.raises(Exception) as exc:
        await service.suggest_table(
            NightTableCreate(**{**base, "title": "Duplicate"}),
            user2,
            now_utc=now_utc,
        )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_cancel_session_frees_table(
    db_session: AsyncSession, night_stack: dict, test_user: dict, second_test_user: dict
):
    service = NightService(db_session)
    user1 = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    user2 = await _as_gm(db_session, second_test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    payload = NightTableCreate(
        occurrence_id=UUID(night_stack["occurrence_id"]),
        room_table_id=UUID(night_stack["room_table_id"]),
        game_system_name="Fate",
        title="Fate game",
        language="en",
        max_players=5,
        publish=True,
    )
    table = await service.suggest_table(payload, user1, now_utc=now_utc)
    table.status = NightTableStatus.CANCELLED.value
    await db_session.commit()

    replacement = await service.suggest_table(
        NightTableCreate(**{**payload.model_dump(), "title": "New game"}),
        user2,
        now_utc=now_utc,
    )
    assert replacement.id != table.id


@pytest.mark.asyncio
async def test_cross_organisation_table_rejected(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    user = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    other_org = Organization(
        id=uuid4(), name="Other Club", slug="other-club", contact_email="o@example.com"
    )
    db_session.add(other_org)
    await db_session.flush()
    other_venue = Venue(id=uuid4(), organization_id=other_org.id, name="Elsewhere")
    other_room = Room(id=uuid4(), venue_id=other_venue.id, name="Room")
    other_table = RoomTable(id=uuid4(), room_id=other_room.id, label="X")
    db_session.add_all([other_venue, other_room, other_table])
    await db_session.commit()

    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    with pytest.raises(Exception) as exc:
        await service.suggest_table(
            NightTableCreate(
                occurrence_id=UUID(night_stack["occurrence_id"]),
                room_table_id=other_table.id,
                game_system_name="D&D",
                title="Wrong org",
                language="en",
                max_players=4,
                publish=True,
            ),
            user,
            now_utc=now_utc,
        )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_night_booking_waitlist_and_promote(
    db_session: AsyncSession, night_stack: dict, test_user: dict, second_test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Fate game",
            language="en",
            max_players=1,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    p1 = await db_session.get(User, UUID(test_user["id"]))
    p2 = await db_session.get(User, UUID(second_test_user["id"]))
    b1 = await service.book_table(table.id, p1)
    b2 = await service.book_table(table.id, p2)
    assert b1.status == "CONFIRMED"
    assert b2.status == "WAITING_LIST"
    await service.cancel_booking(b1.id, p1)
    await db_session.refresh(b2)
    assert b2.status == "CONFIRMED"


@pytest.mark.asyncio
async def test_list_my_bookings(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Mine",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(test_user["id"]))
    await service.book_table(table.id, player)
    rows = await service.list_my_bookings(player)
    assert len(rows) >= 1
    assert rows[0]["table_title"] == "Mine"
    assert rows[0]["organization_timezone"] == "Europe/Amsterdam"


@pytest.mark.asyncio
async def test_book_table_queues_confirmation_email_task(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Fate game",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(test_user["id"]))
    await service.book_table(table.id, player)
    tasks = service.consume_email_tasks()
    assert any(t["kind"] == "booking_confirmed" for t in tasks)


@pytest.mark.asyncio
async def test_promote_waitlist_skips_player_with_overlapping_booking(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    third_test_user: dict,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    room2 = Room(id=uuid4(), venue_id=UUID(night_stack["venue_id"]), name="Side")
    rt2 = RoomTable(id=uuid4(), room_id=room2.id, label="B")
    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ2 = NightOccurrence(
        id=uuid4(),
        series_id=occ.series_id,
        starts_at=occ.starts_at + timedelta(hours=2),
        ends_at=occ.ends_at + timedelta(hours=1),
        status=NightOccurrenceStatus.SCHEDULED.value,
    )
    db_session.add_all([room2, rt2, occ2])
    await db_session.commit()

    table_a = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Table A",
            language="en",
            max_players=1,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    gm2 = await _as_gm(
        db_session, second_test_user["id"], night_stack["organization_id"]
    )
    table_b = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occ2.id,
            room_table_id=rt2.id,
            game_system_name="Fate",
            title="Table B",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm2,
        now_utc=now_utc,
    )
    p1 = await db_session.get(User, UUID(test_user["id"]))
    p2 = await db_session.get(User, UUID(second_test_user["id"]))
    p3 = await db_session.get(User, UUID(third_test_user["id"]))
    b1 = await service.book_table(table_a.id, p1)
    assert b1.status == "CONFIRMED"
    b2 = await service.book_table(table_a.id, p2)
    assert b2.status == "WAITING_LIST"
    b3 = await service.book_table(table_a.id, p3)
    assert b3.status == "WAITING_LIST"
    db_session.add(
        NightBooking(
            id=uuid4(),
            night_table_id=table_b.id,
            user_id=p2.id,
            status=NightBookingStatus.CONFIRMED.value,
        )
    )
    await db_session.commit()
    await service.cancel_booking(b1.id, p1)
    await db_session.refresh(b2)
    await db_session.refresh(b3)
    assert b2.status == "WAITING_LIST"
    assert b3.status == "CONFIRMED"


@pytest.mark.asyncio
async def test_booking_rejects_when_waitlist_disabled(
    db_session: AsyncSession, night_stack: dict, test_user: dict, second_test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    series = await service._get_series(UUID(night_stack["series_id"]))
    series.waitlist_enabled = False
    await db_session.commit()
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="No waitlist",
            language="en",
            max_players=1,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    p1 = await db_session.get(User, UUID(test_user["id"]))
    p2 = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, p1)
    with pytest.raises(Exception) as exc:
        await service.book_table(table.id, p2)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_booking_rejects_when_waitlist_at_capacity(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    third_test_user: dict,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Capped waitlist",
            language="en",
            max_players=1,
            max_waitlist=1,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    p1 = await db_session.get(User, UUID(test_user["id"]))
    p2 = await db_session.get(User, UUID(second_test_user["id"]))
    p3 = await db_session.get(User, UUID(third_test_user["id"]))
    await service.book_table(table.id, p1)
    await service.book_table(table.id, p2)
    with pytest.raises(Exception) as exc:
        await service.book_table(table.id, p3)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_booking_rejects_under_min_age(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    player = await db_session.get(User, UUID(test_user["id"]))
    player.birth_date = date(2015, 1, 1)
    await db_session.commit()
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Cyberpunk",
            title="18+",
            language="en",
            min_age=18,
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    with pytest.raises(Exception) as exc:
        await service.book_table(table.id, player)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_suggest_table_api_conflict(
    admin_client: AsyncClient,
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    service = NightService(db_session)
    user1 = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    await _as_gm(db_session, second_test_user["id"], night_stack["organization_id"])
    await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Pathfinder",
            title="PF2",
            language="nl",
            max_players=4,
            publish=True,
        ),
        user1,
        now_utc=now_utc,
    )
    resp = await client.post(
        "/api/v1/nights/tables",
        json={
            "occurrence_id": night_stack["occurrence_id"],
            "room_table_id": night_stack["room_table_id"],
            "game_system_name": "Starfinder",
            "title": "SF",
            "language": "en",
            "max_players": 4,
            "publish": True,
        },
        headers={"X-User-ID": second_test_user["id"]},
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_public_organizers_list(
    client: AsyncClient, db_session: AsyncSession, night_stack: dict, test_user: dict
):
    from app.domain.organization.entity import OrganizationMembership
    from app.domain.shared.entity import OrganizationMembershipRole
    from uuid import UUID

    anon = await client.get("/api/v1/nights/organizers")
    assert anon.status_code == 401

    db_session.add(
        OrganizationMembership(
            user_id=UUID(test_user["id"]),
            organization_id=UUID(night_stack["organization_id"]),
            role=OrganizationMembershipRole.MEMBER.value,
        )
    )
    await db_session.commit()

    resp = await client.get(
        "/api/v1/nights/organizers",
        headers={"X-User-ID": test_user["id"]},
    )
    assert resp.status_code == 200
    ids = {item["id"] for item in resp.json()}
    assert night_stack["organization_id"] in ids


@pytest.mark.asyncio
async def test_public_org_excluded_from_organizers_for_non_member(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    second_test_user: dict,
):
    from app.domain.organization.entity import Organization
    from uuid import UUID

    org = await db_session.get(Organization, UUID(night_stack["organization_id"]))
    org.is_public = True
    await db_session.commit()

    resp = await client.get(
        "/api/v1/nights/organizers",
        headers={"X-User-ID": second_test_user["id"]},
    )
    assert resp.status_code == 200
    ids = {item["id"] for item in resp.json()}
    assert night_stack["organization_id"] not in ids


@pytest.mark.asyncio
async def test_private_org_excluded_from_open_occurrences(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    second_test_user: dict,
):
    org = await db_session.get(Organization, UUID(night_stack["organization_id"]))
    org.is_public = False
    await db_session.commit()

    anon = await client.get("/api/v1/nights/occurrences/open")
    assert anon.status_code == 401

    headers = {"X-User-ID": second_test_user["id"]}
    resp = await client.get("/api/v1/nights/occurrences/open", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []

    resp2 = await client.get(
        f"/api/v1/nights/occurrences/open?organization_id={night_stack['organization_id']}",
        headers=headers,
    )
    assert resp2.status_code == 200
    assert resp2.json() == []


@pytest.mark.asyncio
async def test_org_admin_forbidden_on_other_org_venue(
    org_admin_client: AsyncClient,
    db_session: AsyncSession,
    test_organization: dict,
):
    other = Organization(
        id=uuid4(),
        name="Other Org",
        slug="other-org",
        is_public=False,
    )
    db_session.add(other)
    await db_session.commit()

    resp = await org_admin_client.post(
        "/api/v1/nights/venues",
        json={
            "organization_id": str(other.id),
            "name": "Hall",
        },
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_night_table_detail(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="Dragon Heist",
            language="en",
            max_players=5,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    anon = await client.get(f"/api/v1/nights/tables/{table.id}")
    assert anon.status_code == 401

    resp = await client.get(
        f"/api/v1/nights/tables/{table.id}",
        headers={"X-User-ID": test_user["id"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "Dragon Heist"
    assert body["game_system_name"] == "D&D"
    assert body["confirmed_count"] == 0


@pytest.mark.asyncio
async def test_once_series_lists_beyond_open_weeks_window(
    db_session: AsyncSession, night_venue: dict
):
    tz = ZoneInfo("Europe/Amsterdam")
    today = datetime.now(tz=tz).date()
    occurs_on = today + timedelta(days=35)
    service = NightService(db_session)
    series = await service.create_series(
        NightSeriesCreate(
            organization_id=UUID(night_venue["organization_id"]),
            name="Special one-off",
            local_start_time=time(19, 0),
            local_end_time=time(23, 0),
            frequency=NightSeriesFrequency.ONCE,
            occurs_on=occurs_on,
        )
    )
    assert series.occurs_on == occurs_on
    viewer = await _member_viewer(db_session, night_venue["organization_id"])
    open_list = await service.list_open_occurrences(
        UUID(night_venue["organization_id"]), viewer=viewer
    )
    assert len(open_list) == 1
    assert open_list[0].series_id == series.id


@pytest.mark.asyncio
async def test_weekly_series_keeps_a_single_open_night(
    db_session: AsyncSession, night_venue: dict
):
    from sqlalchemy import select

    tz = ZoneInfo("Europe/Amsterdam")
    wednesday = datetime(2026, 12, 2, 12, 0, tzinfo=tz)
    assert wednesday.weekday() == 2
    org_id = UUID(night_venue["organization_id"])
    series = NightSeries(
        id=uuid4(),
        organization_id=org_id,
        name="Wednesday RPG",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=2,
        starts_on=date(2026, 12, 1),
    )
    later = datetime(2026, 12, 9, 19, 0, tzinfo=tz)
    db_session.add(series)
    await db_session.flush()
    db_session.add(
        NightOccurrence(
            id=uuid4(),
            series_id=series.id,
            starts_at=later.astimezone(ZoneInfo("UTC")),
            ends_at=(later + timedelta(hours=4)).astimezone(ZoneInfo("UTC")),
            status=NightOccurrenceStatus.SCHEDULED.value,
        )
    )
    await db_session.commit()

    service = NightService(db_session)
    wednesday_utc = wednesday.astimezone(ZoneInfo("UTC"))
    await service.materialize_open_occurrences(series.id, now_utc=wednesday_utc)

    stored = await db_session.execute(
        select(NightOccurrence).where(NightOccurrence.series_id == series.id)
    )
    dates = sorted(
        occ.starts_at.astimezone(tz).date() for occ in stored.scalars().all()
    )
    assert dates == [
        date(2026, 12, 2),
        date(2026, 12, 9),
        date(2026, 12, 16),
        date(2026, 12, 23),
    ]

    viewer = await _member_viewer(db_session, org_id)
    open_list = await service.list_open_occurrences(
        org_id, viewer=viewer, now_utc=wednesday_utc
    )
    assert len(open_list) == 1
    assert open_list[0].starts_at.astimezone(tz).date() == date(2026, 12, 2)

    thursday_utc = datetime(2026, 12, 3, 12, 0, tzinfo=tz).astimezone(ZoneInfo("UTC"))
    open_list = await service.list_open_occurrences(
        org_id, viewer=viewer, now_utc=thursday_utc
    )
    assert len(open_list) == 1
    assert open_list[0].starts_at.astimezone(tz).date() == date(2026, 12, 9)

    stored = await db_session.execute(
        select(NightOccurrence).where(NightOccurrence.series_id == series.id)
    )
    dates = sorted(
        occ.starts_at.astimezone(tz).date() for occ in stored.scalars().all()
    )
    # Past empty night is swept; planning keeps a rolling window of four upcoming dates.
    assert dates == [
        date(2026, 12, 9),
        date(2026, 12, 16),
        date(2026, 12, 23),
        date(2026, 12, 30),
    ]


@pytest.mark.asyncio
async def test_create_room_table_without_capacity(
    admin_client: AsyncClient, night_venue: dict
):
    resp = await admin_client.post(
        "/api/v1/nights/room-tables",
        json={"room_id": night_venue["room_id"], "label": "T2"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["label"] == "T2"
    assert body["room_id"] == night_venue["room_id"]
    assert body["max_players"] == 6


@pytest.mark.asyncio
async def test_update_and_delete_venue_when_unused(
    admin_client: AsyncClient, night_venue: dict
):
    venue_id = night_venue["venue_id"]
    patch = await admin_client.patch(
        f"/api/v1/nights/venues/{venue_id}",
        json={"name": "Renamed Hall", "address": ""},
    )
    assert patch.status_code == 200
    assert patch.json()["name"] == "Renamed Hall"
    assert patch.json()["address"] is None

    room_id = night_venue["room_id"]
    room_patch = await admin_client.patch(
        f"/api/v1/nights/rooms/{room_id}",
        json={"name": "Upstairs"},
    )
    assert room_patch.status_code == 200
    assert room_patch.json()["name"] == "Upstairs"

    table_id = night_venue["room_table_id"]
    table_del = await admin_client.delete(f"/api/v1/nights/room-tables/{table_id}")
    assert table_del.status_code == 204

    room_del = await admin_client.delete(f"/api/v1/nights/rooms/{room_id}")
    assert room_del.status_code == 204

    venue_del = await admin_client.delete(f"/api/v1/nights/venues/{venue_id}")
    assert venue_del.status_code == 204


@pytest.mark.asyncio
async def test_delete_room_table_conflict_when_session_exists(
    admin_client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    service = NightService(db_session)
    gm = await _as_gm(
        db_session, test_user["id"], night_stack["organization_id"]
    )
    await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="In use",
            language="en",
            max_players=5,
            publish=True,
        ),
        gm,
    )
    resp = await admin_client.delete(
        f"/api/v1/nights/room-tables/{night_stack['room_table_id']}"
    )
    assert resp.status_code == 409
    assert "session" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_once_series_api_rejects_missing_occurs_on(
    admin_client: AsyncClient, test_organization: dict
):
    resp = await admin_client.post(
        "/api/v1/nights/series",
        json={
            "organization_id": test_organization["id"],
            "name": "Missing date",
            "local_start_time": "19:00:00",
            "local_end_time": "23:00:00",
            "frequency": "ONCE",
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_once_series_api(
    admin_client: AsyncClient,
    client: AsyncClient,
    db_session: AsyncSession,
    test_organization: dict,
    test_user: dict,
):
    await _member_viewer(db_session, test_organization["id"], test_user["id"])
    tz = ZoneInfo("Europe/Amsterdam")
    occurs_on = (datetime.now(tz=tz).date() + timedelta(days=40)).isoformat()
    resp = await admin_client.post(
        "/api/v1/nights/series",
        json={
            "organization_id": test_organization["id"],
            "name": "Holiday night",
            "local_start_time": "19:00:00",
            "local_end_time": "23:00:00",
            "frequency": "ONCE",
            "occurs_on": occurs_on,
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["frequency"] == "ONCE"
    assert body["occurs_on"] == occurs_on

    open_resp = await client.get(
        f"/api/v1/nights/occurrences/open?organization_id={test_organization['id']}",
        headers={"X-User-ID": test_user["id"]},
    )
    assert open_resp.status_code == 200
    assert len(open_resp.json()) == 1


@pytest.mark.asyncio
async def test_rejects_legacy_global_admin_role(
    admin_client: AsyncClient, test_user: dict
):
    resp = await admin_client.patch(
        f"/api/v1/admin/users/{test_user['id']}/role",
        json={"global_role": "ADMIN"},
    )
    assert resp.status_code in (400, 422)


async def _suggest_table_for_user(
    db_session: AsyncSession, night_stack: dict, user: User
) -> NightTable:
    service = NightService(db_session)
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    await _as_gm(db_session, str(user.id), night_stack["organization_id"])
    user = await db_session.get(User, user.id)
    return await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Pathfinder",
            title="Original title",
            language="en",
            max_players=4,
            publish=True,
        ),
        user,
        now_utc=now_utc,
    )


@pytest.mark.asyncio
async def test_creator_can_update_night_table(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    user = await db_session.get(User, UUID(test_user["id"]))
    table = await _suggest_table_for_user(db_session, night_stack, user)

    resp = await client.patch(
        f"/api/v1/nights/tables/{table.id}",
        json={
            "title": "Updated title",
            "description": "<p>Details</p><script>alert(1)</script>",
        },
        headers={"X-User-ID": test_user["id"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "Updated title"
    assert "<script>" not in (body.get("description") or "")

    anon = await client.get(f"/api/v1/nights/tables/{table.id}")
    assert anon.status_code == 401

    authed = await client.get(
        f"/api/v1/nights/tables/{table.id}",
        headers={"X-User-ID": test_user["id"]},
    )
    assert authed.json()["host"]["user_id"] == test_user["id"]


@pytest.mark.asyncio
async def test_update_night_table_forbidden_for_non_creator(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    user = await db_session.get(User, UUID(test_user["id"]))
    table = await _suggest_table_for_user(db_session, night_stack, user)

    resp = await client.patch(
        f"/api/v1/nights/tables/{table.id}",
        json={"title": "Hijacked"},
        headers={"X-User-ID": second_test_user["id"]},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_update_max_players_below_confirmed_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    service = NightService(db_session)
    gm = await db_session.get(User, UUID(test_user["id"]))
    table = await _suggest_table_for_user(db_session, night_stack, gm)
    p1 = await db_session.get(User, UUID(test_user["id"]))
    p2 = await db_session.get(User, UUID(second_test_user["id"]))
    await service.book_table(table.id, p1)
    await service.book_table(table.id, p2)

    resp = await client.patch(
        f"/api/v1/nights/tables/{table.id}",
        json={"max_players": 1},
        headers={"X-User-ID": test_user["id"]},
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_player_cannot_create_table(
    client: AsyncClient, night_stack: dict, test_user: dict
):
    resp = await client.post(
        "/api/v1/nights/tables",
        json={"title": "Draft only", "publish": False},
        headers={"X-User-ID": test_user["id"]},
    )
    assert resp.status_code == 403


async def _overlapping_occurrence_stack(
    db_session: AsyncSession, night_stack: dict
) -> dict:
    """Second open occurrence with the same time window and an extra room table."""
    series_id = UUID(night_stack["series_id"])
    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ2 = NightOccurrence(
        id=uuid4(),
        series_id=series_id,
        starts_at=occ.starts_at + timedelta(hours=2),
        ends_at=occ.ends_at + timedelta(hours=1),
        status=NightOccurrenceStatus.SCHEDULED.value,
    )
    room2 = Room(id=uuid4(), venue_id=UUID(night_stack["venue_id"]), name="Side")
    rt2 = RoomTable(id=uuid4(), room_id=room2.id, label="T2")
    db_session.add_all([occ2, room2, rt2])
    await db_session.commit()
    return {
        **night_stack,
        "overlap_occurrence_id": str(occ2.id),
        "overlap_room_table_id": str(rt2.id),
    }


@pytest.mark.asyncio
async def test_gm_publish_rejects_overlapping_tables_on_create(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    stack = await _overlapping_occurrence_stack(db_session, night_stack)
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], stack["organization_id"])
    start = stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    base = dict(
        game_system_name="Fate",
        language="en",
        max_players=5,
        publish=True,
    )
    await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(stack["occurrence_id"]),
            room_table_id=UUID(stack["room_table_id"]),
            title="First table",
            **base,
        ),
        gm,
        now_utc=now_utc,
    )
    with pytest.raises(Exception) as exc:
        await service.create_table(
            NightTableCreate(
                occurrence_id=UUID(stack["overlap_occurrence_id"]),
                room_table_id=UUID(stack["overlap_room_table_id"]),
                title="Overlapping table",
                **base,
            ),
            gm,
            now_utc=now_utc,
        )
    assert exc.value.status_code == 409
    assert exc.value.detail == "gm_schedule_overlap"


@pytest.mark.asyncio
async def test_gm_publish_draft_rejects_overlap_and_stays_draft(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    from app.domain.night.schemas import GameSystemCreate

    stack = await _overlapping_occurrence_stack(db_session, night_stack)
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], stack["organization_id"])
    start = stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(stack["occurrence_id"]),
            room_table_id=UUID(stack["room_table_id"]),
            game_system_name="Fate",
            title="Published first",
            language="en",
            max_players=5,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    draft = await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(stack["overlap_occurrence_id"]),
            room_table_id=UUID(stack["overlap_room_table_id"]),
            game_system_name="Fate",
            title="Draft overlap",
            language="en",
            max_players=4,
            publish=False,
        ),
        gm,
        now_utc=now_utc,
    )
    assert draft.status == NightTableStatus.DRAFT.value
    system = await service.get_or_create_game_system(GameSystemCreate(name="Fate"))
    draft.game_system_id = system.id
    await db_session.commit()
    with pytest.raises(Exception) as exc:
        await service.publish_table(draft.id, gm, now_utc=now_utc)
    assert exc.value.status_code == 409
    assert exc.value.detail == "gm_schedule_overlap"
    await db_session.refresh(draft)
    assert draft.status == NightTableStatus.DRAFT.value


@pytest.mark.asyncio
async def test_draft_and_publish_flow(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    from app.domain.night.schemas import GameSystemCreate

    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    draft = await service.create_table(
        NightTableCreate(title="Work in progress", publish=False),
        gm,
    )
    assert draft.status == NightTableStatus.DRAFT.value

    with pytest.raises(Exception) as exc:
        await service.publish_table(draft.id, gm)
    assert exc.value.status_code == 400

    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    draft.occurrence_id = UUID(night_stack["occurrence_id"])
    draft.room_table_id = UUID(night_stack["room_table_id"])
    draft.room_table_reserved_at = now_utc - timedelta(hours=1)
    draft.language = "en"
    draft.max_players = 4
    system = await service.get_or_create_game_system(GameSystemCreate(name="D&D"))
    draft.game_system_id = system.id
    await db_session.commit()
    published = await service.publish_table(draft.id, gm, now_utc=now_utc)
    assert published.status == NightTableStatus.PUBLISHED.value


@pytest.mark.asyncio
async def test_end_of_night_awards_credit_once(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    admin_client: AsyncClient,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Blades",
            title="Heist",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    player = await db_session.get(User, UUID(second_test_user["id"]))
    booking = await service.book_table(table.id, player)

    from sqlalchemy import func, select

    from app.domain.gm_credit.entity import GmCreditLedgerEntry
    from app.domain.night.entity import NightOccurrence
    from app.services.night.gm_credit_sweep import award_due_session_credits

    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.ends_at = datetime.now(tz=ZoneInfo("UTC")) - timedelta(hours=1)
    await db_session.commit()

    close_resp = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/close",
        json={"payments": [{"booking_id": str(booking.id), "paid": False}]},
    )
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == NightTableStatus.SESSION_COMPLETED.value

    await award_due_session_credits(db_session)

    ledger_count = await db_session.execute(
        select(func.count(GmCreditLedgerEntry.id)).where(
            GmCreditLedgerEntry.night_table_id == table.id
        )
    )
    assert ledger_count.scalar_one() == 1

    close_again = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/close",
        json={"payments": [{"booking_id": str(booking.id), "paid": True}]},
    )
    assert close_again.status_code == 200
    assert close_again.json()["status"] == NightTableStatus.COMPLETED.value
    ledger_count = await db_session.execute(
        select(func.count(GmCreditLedgerEntry.id)).where(
            GmCreditLedgerEntry.night_table_id == table.id
        )
    )
    assert ledger_count.scalar_one() == 1


@pytest.mark.asyncio
async def test_cancel_hides_from_public_list(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    client: AsyncClient,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Cancel me",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    listed = await service.list_tables_for_occurrence(UUID(night_stack["occurrence_id"]))
    assert any(t.id == table.id for t in listed)

    await service.cancel_table(table.id, gm)
    listed_after = await service.list_tables_for_occurrence(
        UUID(night_stack["occurrence_id"])
    )
    assert not any(t.id == table.id for t in listed_after)

    anon = await client.get(f"/api/v1/nights/tables/{table.id}")
    assert anon.status_code == 401

    authed = await client.get(
        f"/api/v1/nights/tables/{table.id}",
        headers={"X-User-ID": second_test_user["id"]},
    )
    assert authed.status_code == 404


@pytest.mark.asyncio
async def test_archive_sweep_amsterdam_week(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Old",
            title="Last week",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    occ.starts_at = datetime.now(tz=ZoneInfo("UTC")) - timedelta(days=10)
    occ.ends_at = occ.starts_at + timedelta(hours=4)
    await db_session.commit()

    archived = await service.run_archive_sweep(datetime.now(tz=ZoneInfo("UTC")))
    assert archived >= 1
    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == NightTableStatus.ARCHIVED.value


@pytest.mark.asyncio
async def test_draft_holds_seat_until_expiry(
    db_session: AsyncSession, night_stack: dict, test_user: dict, second_test_user: dict
):
    service = NightService(db_session)
    gm1 = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm2 = await _as_gm(db_session, second_test_user["id"], night_stack["organization_id"])
    occurrence_id = UUID(night_stack["occurrence_id"])
    room_table_id = UUID(night_stack["room_table_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=7)).astimezone(ZoneInfo("UTC"))

    await service.create_table(
        NightTableCreate(
            title="Draft hold",
            publish=False,
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
        ),
        gm1,
        now_utc=now_utc,
    )

    taken = await service.taken_room_table_ids_for_occurrence(
        occurrence_id, now_utc=now_utc
    )
    assert room_table_id in taken

    with pytest.raises(Exception) as exc:
        await service.suggest_table(
            NightTableCreate(
                occurrence_id=occurrence_id,
                room_table_id=room_table_id,
                game_system_name="Pathfinder",
                title="Published game",
                language="en",
                max_players=5,
                publish=True,
            ),
            gm2,
            now_utc=now_utc,
        )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_draft_hold_expires_after_two_days(
    db_session: AsyncSession, night_stack: dict, test_user: dict, second_test_user: dict
):
    service = NightService(db_session)
    gm1 = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm2 = await _as_gm(db_session, second_test_user["id"], night_stack["organization_id"])
    occurrence_id = UUID(night_stack["occurrence_id"])
    room_table_id = UUID(night_stack["room_table_id"])
    start = night_stack["occurrence_start"]
    reserved_at = (start - timedelta(days=7)).astimezone(ZoneInfo("UTC"))
    after_expiry = reserved_at + timedelta(days=2, seconds=1)

    draft = await service.create_table(
        NightTableCreate(
            title="Draft hold",
            publish=False,
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
        ),
        gm1,
        now_utc=reserved_at,
    )
    assert draft.room_table_reserved_at == reserved_at

    taken = await service.taken_room_table_ids_for_occurrence(
        occurrence_id, now_utc=after_expiry
    )
    assert room_table_id not in taken

    await db_session.refresh(draft)
    assert draft.room_table_id is None

    published = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
            game_system_name="Pathfinder",
            title="Published game",
            language="en",
            max_players=5,
            publish=True,
        ),
        gm2,
        now_utc=after_expiry,
    )
    assert published.status == NightTableStatus.PUBLISHED.value


@pytest.mark.asyncio
async def test_draft_hold_two_hours_when_occurrence_within_48h(
    db_session: AsyncSession, night_stack: dict, test_user: dict, second_test_user: dict
):
    service = NightService(db_session)
    gm1 = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm2 = await _as_gm(db_session, second_test_user["id"], night_stack["organization_id"])
    occurrence_id = UUID(night_stack["occurrence_id"])
    room_table_id = UUID(night_stack["room_table_id"])
    start = night_stack["occurrence_start"]
    reserved_at = (start - timedelta(hours=36)).astimezone(ZoneInfo("UTC"))
    within_hold = reserved_at + timedelta(hours=1)
    after_expiry = reserved_at + timedelta(hours=2, seconds=1)

    await service.create_table(
        NightTableCreate(
            title="Near draft",
            publish=False,
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
        ),
        gm1,
        now_utc=reserved_at,
    )

    taken_active = await service.taken_room_table_ids_for_occurrence(
        occurrence_id, now_utc=within_hold
    )
    assert room_table_id in taken_active

    taken_after = await service.taken_room_table_ids_for_occurrence(
        occurrence_id, now_utc=after_expiry
    )
    assert room_table_id not in taken_after

    published = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
            game_system_name="Fate",
            title="After hold",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm2,
        now_utc=after_expiry,
    )
    assert published.status == NightTableStatus.PUBLISHED.value


@pytest.mark.asyncio
async def test_draft_hold_drops_when_entering_48h_window(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    occurrence_id = UUID(night_stack["occurrence_id"])
    room_table_id = UUID(night_stack["room_table_id"])
    start = night_stack["occurrence_start"]
    reserved_at = (start - timedelta(days=4)).astimezone(ZoneInfo("UTC"))
    inside_window = start - timedelta(days=1)

    draft = await service.create_table(
        NightTableCreate(
            title="Long draft",
            publish=False,
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
        ),
        gm,
        now_utc=reserved_at,
    )
    assert draft.room_table_id == room_table_id

    await service.release_expired_draft_room_holds(inside_window)
    await db_session.refresh(draft)
    assert draft.room_table_id is None
    assert draft.room_table_reserved_at is None


@pytest.mark.asyncio
async def test_cancel_table_frees_taken_room_table(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    occurrence_id = UUID(night_stack["occurrence_id"])
    room_table_id = UUID(night_stack["room_table_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))

    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
            game_system_name="Savage Worlds",
            title="Release me",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    taken = await service.taken_room_table_ids_for_occurrence(occurrence_id)
    assert room_table_id in taken

    await service.cancel_table(table.id, gm)
    taken_after = await service.taken_room_table_ids_for_occurrence(occurrence_id)
    assert room_table_id not in taken_after


@pytest.mark.asyncio
async def test_cancel_occurrence_cancels_draft(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    occurrence_id = UUID(night_stack["occurrence_id"])
    room_table_id = UUID(night_stack["room_table_id"])

    draft = await service.create_table(
        NightTableCreate(
            title="Night draft",
            publish=False,
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
        ),
        gm,
    )

    await service.cancel_occurrence(occurrence_id)
    refreshed = await db_session.get(NightTable, draft.id)
    assert refreshed.status == NightTableStatus.CANCELLED.value
    assert refreshed.cancelled_at is not None


@pytest.mark.asyncio
async def test_night_host_requires_org_membership(
    client: AsyncClient, db_session: AsyncSession, night_stack: dict, test_user: dict
):
    user = await db_session.get(User, UUID(test_user["id"]))
    user.global_role = GlobalRole.USER
    await db_session.commit()
    resp = await client.post(
        "/api/v1/nights/tables",
        json={
            "title": "No membership",
            "publish": False,
            "occurrence_id": night_stack["occurrence_id"],
        },
        headers={"X-User-ID": test_user["id"]},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_private_org_visible_to_member_only(
    client: AsyncClient,
    db_session: AsyncSession,
    test_organization: dict,
    test_user: dict,
    night_stack: dict,
):
    org = await db_session.get(Organization, UUID(test_organization["id"]))
    org.is_public = False
    await db_session.commit()

    guest = await client.get("/api/v1/nights/organizers")
    assert guest.status_code == 401

    from app.domain.organization.entity import OrganizationMembership
    from app.domain.shared.entity import OrganizationMembershipRole

    db_session.add(
        OrganizationMembership(
            user_id=UUID(test_user["id"]),
            organization_id=UUID(test_organization["id"]),
            role=OrganizationMembershipRole.MEMBER.value,
        )
    )
    await db_session.commit()

    member = await client.get(
        "/api/v1/nights/organizers",
        headers={"X-User-ID": test_user["id"]},
    )
    assert member.status_code == 200
    assert any(o["id"] == test_organization["id"] for o in member.json())


@pytest.mark.asyncio
async def test_org_admin_assigns_gm_member(
    org_admin_client: AsyncClient, test_organization: dict, second_test_user: dict
):
    gm = await org_admin_client.post(
        f"/api/v1/organizations/{test_organization['id']}/members",
        json={"user_id": second_test_user["id"], "role": "GM"},
    )
    assert gm.status_code == 201
    assert gm.json()["role"] == "GM"


@pytest.mark.asyncio
async def test_admin_cancel_restore_table_and_booking(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Restore me",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    p1 = await db_session.get(User, UUID(test_user["id"]))
    booking = await service.book_table(table.id, p1)

    await service.cancel_table(table.id, gm)
    await db_session.refresh(table)
    await db_session.refresh(booking)
    assert table.status == NightTableStatus.CANCELLED.value
    assert table.cancel_cause == NightCancelCause.ADMIN.value
    assert table.status_before_cancel == NightTableStatus.PUBLISHED.value
    assert booking.status == NightBookingStatus.CANCELLED.value
    assert booking.cancel_cause == NightCancelCause.ADMIN.value

    await service.restore_table(table.id, gm)
    await db_session.refresh(table)
    await db_session.refresh(booking)
    assert table.status == NightTableStatus.PUBLISHED.value
    assert table.cancel_cause is None
    assert booking.status == NightBookingStatus.CONFIRMED.value
    assert booking.cancel_cause is None


@pytest.mark.asyncio
async def test_restore_table_keeps_player_cancelled_booking(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Fate",
            title="Mixed bookings",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    p1 = await db_session.get(User, UUID(test_user["id"]))
    p2 = await db_session.get(User, UUID(second_test_user["id"]))
    b1 = await service.book_table(table.id, p1)
    b2 = await service.book_table(table.id, p2)
    await service.cancel_booking(b2.id, p2)
    await db_session.refresh(b2)
    assert b2.status == NightBookingStatus.CANCELLED.value
    assert b2.cancel_cause is None

    await service.cancel_table(table.id, gm)
    await service.restore_table(table.id, gm)
    await db_session.refresh(b1)
    await db_session.refresh(b2)
    assert b1.status == NightBookingStatus.CONFIRMED.value
    assert b2.status == NightBookingStatus.CANCELLED.value


@pytest.mark.asyncio
async def test_restore_table_409_when_room_taken(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    service = NightService(db_session)
    gm1 = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm2 = await _as_gm(db_session, second_test_user["id"], night_stack["organization_id"])
    occurrence_id = UUID(night_stack["occurrence_id"])
    room_table_id = UUID(night_stack["room_table_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))

    table_a = await service.suggest_table(
        NightTableCreate(
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
            game_system_name="A",
            title="First",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm1,
        now_utc=now_utc,
    )
    await service.cancel_table(table_a.id, gm1)

    await service.suggest_table(
        NightTableCreate(
            occurrence_id=occurrence_id,
            room_table_id=room_table_id,
            game_system_name="B",
            title="Second",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm2,
        now_utc=now_utc,
    )

    with pytest.raises(Exception) as exc:
        await service.restore_table(table_a.id, gm1)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_restore_table_api(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="API",
            title="API restore",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    cancel_resp = await client.post(
        f"/api/v1/nights/tables/{table.id}/cancel",
        headers={"X-User-ID": test_user["id"]},
    )
    assert cancel_resp.status_code == 200
    restore_resp = await client.post(
        f"/api/v1/nights/tables/{table.id}/restore",
        headers={"X-User-ID": test_user["id"]},
    )
    assert restore_resp.status_code == 200
    assert restore_resp.json()["status"] == NightTableStatus.PUBLISHED.value
