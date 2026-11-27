"""Club night fixture data shared by seed_db."""
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.domain.night.entity import (
    GameSystem,
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.organization.entity import Organization
from app.domain.shared.entity import (
    NightBookingStatus,
    NightOccurrenceStatus,
    NightSeriesFrequency,
    NightTableStatus,
)
from app.services.night.game_system_normalize import normalize_game_system_name
from app.services.night.recurrence import occurrence_bounds_for_date

_RPG_SYSTEMS_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "rpg_systems.txt"
_SEED_IMAGE_URLS: dict[str, str] = {
    "dungeons and dragons 5e": "/game-systems/dungeons-and-dragons-5e.png",
    "pathfinder 2e": "/game-systems/pathfinder-2e.png",
    "call of cthulhu": "/game-systems/call-of-cthulhu.png",
    "blades in the dark": "/game-systems/blades-in-the-dark.png",
}

_IMAGE_KEYS = tuple(_SEED_IMAGE_URLS.keys())
    "dungeons and dragons 5e",
    "pathfinder 2e",
    "call of cthulhu",
    "blades in the dark",
)


@dataclass
class TableFixture:
    title: str
    description: str
    gm_user_id: UUID
    game_system_id: UUID
    max_players: int
    min_players: int = 2
    language: str = "en"
    min_age: int | None = None
    confirmed_user_ids: list[UUID] = field(default_factory=list)
    cancelled_today_user_ids: list[UUID] = field(default_factory=list)
    waiting_user_ids: list[UUID] = field(default_factory=list)
    paid_user_ids: list[UUID] = field(default_factory=list)
    status: str = NightTableStatus.PUBLISHED.value
    cancelled_at: datetime | None = None
    occurrence_weeks_offset: int = 0
    close_credit_awarded: bool = False


def load_rpg_system_names() -> list[tuple[str, str]]:
    """Return (display name, normalized name) from the RPG system catalog."""
    seen: dict[str, str] = {}
    specs: list[tuple[str, str]] = []
    for raw in _RPG_SYSTEMS_FILE.read_text(encoding="utf-8").splitlines():
        name = raw.strip()
        if not name or name.startswith("#"):
            continue
        normalized = normalize_game_system_name(name)
        if not normalized:
            raise ValueError(f"RPG system name normalizes to empty: {name!r}")
        previous = seen.get(normalized)
        if previous is not None:
            raise ValueError(
                f"Duplicate RPG system after normalize: {name!r} and {previous!r}"
            )
        seen[normalized] = name
        specs.append((name, normalized))
    required = _IMAGE_KEYS
    missing = [key for key in required if key not in seen]
    if missing:
        raise ValueError(f"RPG system catalog is missing {', '.join(missing)}")
    return specs


async def seed_game_systems(session) -> dict[str, UUID]:
    by_key: dict[str, UUID] = {}
    for name, normalized in load_rpg_system_names():
        external_url = _SEED_IMAGE_URLS.get(normalized)
        system = GameSystem(
            id=uuid4(),
            name=name,
            normalized_name=normalized,
            image_external_url=external_url,
        )
        session.add(system)
        by_key[normalized] = system.id
    await session.flush()
    return by_key


def _next_weekday(today, weekday: int):
    days_ahead = (weekday - today.weekday()) % 7 or 7
    return today + timedelta(days=days_ahead)


async def _plant_table(
    session,
    occurrence: NightOccurrence,
    room_table: RoomTable,
    spec: TableFixture,
    *,
    now: datetime,
) -> None:
    published = spec.status == NightTableStatus.PUBLISHED.value
    confirmed = len(spec.confirmed_user_ids)
    if published:
        if confirmed > spec.max_players:
            raise ValueError(f"{spec.title} has more confirmed players than seats")
        if spec.cancelled_today_user_ids and confirmed >= spec.max_players:
            raise ValueError(f"{spec.title} is still full after today's cancellation")
        if spec.waiting_user_ids and confirmed < spec.max_players:
            raise ValueError(f"{spec.title} has a waitlist while seats are still open")
    involved = (
        set(spec.confirmed_user_ids)
        | set(spec.cancelled_today_user_ids)
        | set(spec.waiting_user_ids)
    )
    if len(involved) != (
        len(spec.confirmed_user_ids)
        + len(spec.cancelled_today_user_ids)
        + len(spec.waiting_user_ids)
    ):
        raise ValueError(f"{spec.title} lists the same user more than once")
    unknown_paid = set(spec.paid_user_ids) - set(spec.confirmed_user_ids)
    if unknown_paid:
        raise ValueError(f"{spec.title} marks a non-confirmed player as paid")

    was_full_today = bool(spec.cancelled_today_user_ids) or confirmed >= spec.max_players
    cancelled_at = spec.cancelled_at
    if spec.status == NightTableStatus.CANCELLED.value and cancelled_at is None:
        cancelled_at = now

    night_table = NightTable(
        id=uuid4(),
        occurrence_id=occurrence.id,
        room_table_id=room_table.id,
        game_system_id=spec.game_system_id,
        created_by_user_id=spec.gm_user_id,
        title=spec.title,
        description=spec.description,
        language=spec.language,
        min_age=spec.min_age,
        min_players=spec.min_players,
        max_players=spec.max_players,
        max_waitlist=2,
        status=spec.status,
        cancelled_at=cancelled_at,
        room_table_reserved_at=now if published else None,
        last_full_at=now if (published and was_full_today) else None,
        close_credit_awarded=spec.close_credit_awarded,
    )
    session.add(night_table)
    await session.flush()

    paid = set(spec.paid_user_ids)
    for user_id in spec.confirmed_user_ids:
        session.add(
            NightBooking(
                id=uuid4(),
                night_table_id=night_table.id,
                user_id=user_id,
                status=NightBookingStatus.CONFIRMED.value,
                paid=user_id in paid,
            )
        )
    for user_id in spec.waiting_user_ids:
        session.add(
            NightBooking(
                id=uuid4(),
                night_table_id=night_table.id,
                user_id=user_id,
                status=NightBookingStatus.WAITING_LIST.value,
            )
        )
    for user_id in spec.cancelled_today_user_ids:
        session.add(
            NightBooking(
                id=uuid4(),
                night_table_id=night_table.id,
                user_id=user_id,
                status=NightBookingStatus.CANCELLED.value,
            )
        )


async def _seed_org_nights(
    session,
    organization_id: UUID,
    *,
    venue_name: str,
    address: str,
    series_name: str,
    weekday: int,
    rooms: list[tuple[str, list[TableFixture]]],
) -> None:
    venue = Venue(
        id=uuid4(),
        organization_id=organization_id,
        name=venue_name,
        address=address,
    )
    session.add(venue)
    seated: list[tuple[RoomTable, TableFixture]] = []
    for room_name, tables in rooms:
        room = Room(id=uuid4(), venue_id=venue.id, name=room_name)
        session.add(room)
        for index, spec in enumerate(tables, start=1):
            room_table = RoomTable(id=uuid4(), room_id=room.id, label=f"T{index}")
            session.add(room_table)
            seated.append((room_table, spec))

    series = NightSeries(
        id=uuid4(),
        organization_id=organization_id,
        name=series_name,
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=weekday,
        open_weeks=8,
    )
    session.add(series)
    await session.flush()

    org = await session.get(Organization, organization_id)
    tz_name = org.timezone if org else "Europe/Amsterdam"
    tz = ZoneInfo(tz_name)
    today = datetime.now(tz=tz).date()
    base_night = _next_weekday(today, weekday)

    offsets = {spec.occurrence_weeks_offset for _, spec in seated}
    occurrences: dict[int, NightOccurrence] = {}
    for offset in sorted(offsets):
        night_date = base_night + timedelta(weeks=offset)
        starts_at, ends_at = occurrence_bounds_for_date(
            tz_name,
            night_date,
            series.local_start_time,
            series.local_end_time,
        )
        occurrence = NightOccurrence(
            id=uuid4(),
            series_id=series.id,
            starts_at=starts_at,
            ends_at=ends_at,
            status=NightOccurrenceStatus.SCHEDULED.value,
        )
        session.add(occurrence)
        occurrences[offset] = occurrence
    await session.flush()

    now = datetime.now(timezone.utc)
    for room_table, spec in seated:
        occurrence = occurrences[spec.occurrence_weeks_offset]
        await _plant_table(session, occurrence, room_table, spec, now=now)


async def seed_leiden_nights(
    session,
    organization_id: UUID,
    *,
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> None:
    """Next Wednesday at Grotius: occupancy samples, draft/cancelled, and last week statuses."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    await _seed_org_nights(
        session,
        organization_id,
        venue_name="Grotius Centre",
        address="Steenschuur 25, 2311 ES Leiden",
        series_name="Wednesday RPG Night",
        weekday=2,
        rooms=[
            (
                "Main hall",
                [
                    TableFixture(
                        title="West Marches",
                        description="Drop-in exploration. No bookings yet.",
                        gm_user_id=gm_ids[0],
                        game_system_id=dnd,
                        max_players=5,
                        language="en",
                    ),
                    TableFixture(
                        title="Open Table",
                        description="Pathfinder intro. Seats still open.",
                        gm_user_id=gm_ids[1],
                        game_system_id=pf2,
                        max_players=4,
                        language="nl",
                    ),
                    TableFixture(
                        title="The Haunting",
                        description="Introductory scenario, two seats taken.",
                        gm_user_id=gm_ids[2],
                        game_system_id=coc,
                        max_players=4,
                        min_age=18,
                        language="nl",
                        confirmed_user_ids=player_ids[0:2],
                        paid_user_ids=player_ids[0:1],
                    ),
                    TableFixture(
                        title="Blades: The Leiden Score",
                        description="Halfway booked heist.",
                        gm_user_id=gm_ids[3],
                        game_system_id=blades,
                        max_players=6,
                        language="en",
                        confirmed_user_ids=player_ids[2:5],
                        paid_user_ids=player_ids[2:4],
                    ),
                    TableFixture(
                        title="Storm King's Thunder",
                        description="Full table with two players waiting.",
                        gm_user_id=gm_ids[4],
                        game_system_id=dnd,
                        max_players=5,
                        language="en",
                        confirmed_user_ids=player_ids[5:10],
                        waiting_user_ids=player_ids[10:12],
                        paid_user_ids=player_ids[5:8],
                    ),
                    TableFixture(
                        title="Untitled Horror One-Shot",
                        description="Draft proposal, not yet published.",
                        gm_user_id=gm_ids[5],
                        game_system_id=coc,
                        max_players=4,
                        min_age=18,
                        language="en",
                        status=NightTableStatus.DRAFT.value,
                    ),
                    TableFixture(
                        title="Cancelled Pub Crawl",
                        description="GM called off this table.",
                        gm_user_id=gm_ids[6],
                        game_system_id=pf2,
                        max_players=4,
                        language="nl",
                        status=NightTableStatus.CANCELLED.value,
                    ),
                ],
            ),
            (
                "Kleine zaal",
                [
                    TableFixture(
                        title="Curse of Strahd",
                        description="Filled this morning. One player cancelled today.",
                        gm_user_id=gm_ids[5],
                        game_system_id=dnd,
                        max_players=5,
                        language="en",
                        confirmed_user_ids=player_ids[12:16],
                        cancelled_today_user_ids=player_ids[16:17],
                        paid_user_ids=player_ids[12:15],
                    ),
                    TableFixture(
                        title="Edge of Darkness",
                        description="Was full. A cancellation earlier today opened one seat.",
                        gm_user_id=gm_ids[6],
                        game_system_id=coc,
                        max_players=4,
                        min_age=18,
                        language="nl",
                        confirmed_user_ids=player_ids[17:20],
                        cancelled_today_user_ids=player_ids[20:21],
                        paid_user_ids=player_ids[17:19],
                    ),
                ],
            ),
            (
                "Last week",
                [
                    TableFixture(
                        title="Finished Delve",
                        description="Session closed; some payments still outstanding.",
                        gm_user_id=gm_ids[0],
                        game_system_id=dnd,
                        max_players=5,
                        language="en",
                        occurrence_weeks_offset=-1,
                        status=NightTableStatus.SESSION_COMPLETED.value,
                        close_credit_awarded=True,
                        confirmed_user_ids=player_ids[0:4],
                        paid_user_ids=player_ids[0:2],
                    ),
                    TableFixture(
                        title="Settled Heist",
                        description="Everyone paid after the session.",
                        gm_user_id=gm_ids[1],
                        game_system_id=blades,
                        max_players=6,
                        language="en",
                        occurrence_weeks_offset=-1,
                        status=NightTableStatus.COMPLETED.value,
                        close_credit_awarded=True,
                        confirmed_user_ids=player_ids[2:6],
                        paid_user_ids=player_ids[2:6],
                    ),
                    TableFixture(
                        title="Archived One-Shot",
                        description="Old table kept for records.",
                        gm_user_id=gm_ids[2],
                        game_system_id=pf2,
                        max_players=4,
                        language="nl",
                        occurrence_weeks_offset=-1,
                        status=NightTableStatus.ARCHIVED.value,
                        close_credit_awarded=True,
                    ),
                ],
            ),
        ],
    )


async def seed_hague_nights(
    session,
    organization_id: UUID,
    *,
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> None:
    """Next Thursday: empty, partial, and tables that filled then lost a seat today."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    await _seed_org_nights(
        session,
        organization_id,
        venue_name="Het Nutshuis",
        address="Riviervismarkt 5, 2513 AM Den Haag",
        series_name="Thursday Game Night",
        weekday=3,
        rooms=[
            (
                "Zaal boven",
                [
                    TableFixture(
                        title="Open Adventure",
                        description="Empty table, seats still open.",
                        gm_user_id=gm_ids[0],
                        game_system_id=dnd,
                        max_players=5,
                        language="nl",
                    ),
                    TableFixture(
                        title="One-Shot Sandbox",
                        description="Published with no players yet.",
                        gm_user_id=gm_ids[1],
                        game_system_id=pf2,
                        max_players=4,
                        language="en",
                    ),
                    TableFixture(
                        title="Candlekeep Heist",
                        description="Two seats taken, three still open.",
                        gm_user_id=gm_ids[2],
                        game_system_id=dnd,
                        max_players=5,
                        language="en",
                        confirmed_user_ids=player_ids[0:2],
                    ),
                    TableFixture(
                        title="The Blades Score",
                        description="Halfway booked.",
                        gm_user_id=gm_ids[3],
                        game_system_id=blades,
                        max_players=6,
                        language="nl",
                        confirmed_user_ids=player_ids[2:5],
                    ),
                    TableFixture(
                        title="Tomb of Annihilation",
                        description="Filled this morning. One player cancelled today.",
                        gm_user_id=gm_ids[4],
                        game_system_id=dnd,
                        max_players=5,
                        language="en",
                        confirmed_user_ids=player_ids[5:9],
                        cancelled_today_user_ids=player_ids[9:10],
                    ),
                    TableFixture(
                        title="Horror at the Museum",
                        description="Was full. A cancellation earlier today opened one seat.",
                        gm_user_id=gm_ids[5],
                        game_system_id=coc,
                        max_players=4,
                        language="nl",
                        confirmed_user_ids=player_ids[10:13],
                        cancelled_today_user_ids=player_ids[13:14],
                    ),
                ],
            ),
        ],
    )