"""Club night fixture data shared by seed_db."""
from datetime import datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.domain.night.entity import GameSystem, NightOccurrence, NightSeries, Room, RoomTable, Venue
from app.domain.shared.entity import NightOccurrenceStatus, NightSeriesFrequency
from app.services.night.recurrence import occurrence_bounds_for_date


async def seed_club_nights(session, organization_id):
    venue = Venue(
        id=uuid4(),
        organization_id=organization_id,
        name="Grotius Centre",
        address="Steenschuur 25, 2311 ES Leiden",
    )
    room_main = Room(id=uuid4(), venue_id=venue.id, name="Main hall")
    tables = [RoomTable(id=uuid4(), room_id=room_main.id, label=f"T{i}") for i in range(1, 5)]
    session.add(venue)
    session.add(room_main)
    for t in tables:
        session.add(t)

    series = NightSeries(
        id=uuid4(),
        organization_id=organization_id,
        name="Wednesday RPG Night",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=2,
        open_weeks=8,
    )
    session.add(series)
    await session.flush()

    from app.domain.organization.entity import Organization

    org = await session.get(Organization, organization_id)
    tz_name = org.timezone if org else "Europe/Amsterdam"
    tz = ZoneInfo(tz_name)
    today = datetime.now(tz=tz).date()
    days_ahead = (2 - today.weekday()) % 7 or 7
    next_wed = today + timedelta(days=days_ahead)
    starts_at, ends_at = occurrence_bounds_for_date(
        tz_name, next_wed, series.local_start_time, series.local_end_time
    )
    session.add(
        NightOccurrence(
            id=uuid4(),
            series_id=series.id,
            starts_at=starts_at,
            ends_at=ends_at,
            status=NightOccurrenceStatus.SCHEDULED.value,
        )
    )

    session.add_all(
        [
            GameSystem(id=uuid4(), name="Dungeons & Dragons 5e", normalized_name="dungeons and dragons 5e"),
            GameSystem(id=uuid4(), name="Call of Cthulhu", normalized_name="call of cthulhu"),
        ]
    )