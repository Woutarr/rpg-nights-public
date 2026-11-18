"""
Development fixtures for Structura Ludis.

Creates a complete dataset for development and testing:
- Users: super admin, organizers, partner staff, GMs, players
- Organizations: main org + partner exhibitors
- User groups with memberships
- Game Categories and Games (RPGs from GROG fixtures + board games)
- Exhibition with zones, tables, time slots
- Game Sessions in various states with realistic player counts
- Bookings (confirmed, waitlist, checked-in)

Usage:
    # First time seeding
    docker compose exec sl-api python -m scripts.seed_db

    # Force reseed (drops and recreates data)
    docker compose exec sl-api python -m scripts.seed_db --force

    # Reset database completely and reseed
    docker compose exec sl-api alembic downgrade base
    docker compose exec sl-api alembic upgrade head
    docker compose exec sl-api python -m scripts.seed_db

Test accounts (password: password123):
    Super Admin:  admin@structura-ludis.dev
    Organizer:    orga@leidenrpg.nl
    Partner:      partner@spellentafel.nl, partner@tafeltop.nl
    GMs:          gm1@example.com, gm2@example.com, gm3@example.com
    Players:      player1@example.com ... player12@example.com

Includes a sample exhibition (Leiden) and club night venues / series for Leiden RPG Nights.
"""
import asyncio
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select, delete

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.domain.models import (
    User,
    Organization,
    UserGroup,
    Exhibition,
    ExhibitionRegistration,
    TimeSlot,
    Zone,
    PhysicalTable,
    GameCategory,
    Game,
    GameSession,
    Booking,
)
from app.domain.user.entity import UserGroupMembership, UserExhibitionRole
from app.domain.shared.entity import (
    GlobalRole,
    ExhibitionRole,
    UserGroupType,
    GroupRole,
    ExhibitionStatus,
    ZoneType,
    PhysicalTableStatus,
    GameComplexity,
    SessionStatus,
    ParticipantRole,
    BookingStatus,
    NightSeriesFrequency,
    NightOccurrenceStatus,
    OrganizationMembershipRole,
)
from app.domain.exhibition.entity import SafetyTool as SafetyToolEntity
from app.domain.night.entity import (
    GameSystem,
    GameSystemAlias,
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightTable,
    Room,
    RoomTable,
    Venue,
)


async def clear_data(session):
    """Clear all seeded data for fresh start."""
    print("Clearing existing data...")
    # Delete in reverse order of dependencies
    await session.execute(delete(NightBooking))
    await session.execute(delete(NightTable))
    await session.execute(delete(NightOccurrence))
    await session.execute(delete(NightSeries))
    await session.execute(delete(GameSystemAlias))
    await session.execute(delete(GameSystem))
    await session.execute(delete(RoomTable))
    await session.execute(delete(Room))
    await session.execute(delete(Venue))
    await session.execute(delete(Booking))
    await session.execute(delete(GameSession))
    await session.execute(delete(SafetyToolEntity))
    await session.execute(delete(TimeSlot))
    await session.execute(delete(PhysicalTable))
    await session.execute(delete(Zone))
    await session.execute(delete(ExhibitionRegistration))
    await session.execute(delete(UserExhibitionRole))
    await session.execute(delete(Exhibition))
    await session.execute(delete(Game))
    await session.execute(delete(GameCategory))
    await session.execute(delete(UserGroupMembership))
    await session.execute(delete(UserGroup))
    await session.execute(delete(Organization))
    await session.execute(delete(User))
    await session.commit()


async def _admin_user(session):
    result = await session.execute(
        select(User).filter_by(email="admin@structura-ludis.dev")
    )
    return result.scalar_one_or_none()


async def _has_partial_seed(session) -> bool:
    """True when fixture rows exist but the seed did not finish (e.g. failed mid-run)."""
    admin = await _admin_user(session)
    if admin:
        return False
    cat = await session.execute(select(GameCategory.id).limit(1))
    return cat.scalar_one_or_none() is not None


async def seed_club_nights(session, organization_id, tz_name: str = "Europe/Amsterdam"):
    """Venues, tables, and a weekly night series for the main organisation."""
    from datetime import time
    from zoneinfo import ZoneInfo

    from app.services.night.recurrence import occurrence_bounds_for_date

    venue = Venue(
        id=uuid4(),
        organization_id=organization_id,
        name="Grotius Centre",
        address="Steenschuur 25, 2311 ES Leiden",
    )
    room_main = Room(id=uuid4(), venue_id=venue.id, name="Main hall")
    venue.rooms = [room_main]
    tables = [
        RoomTable(id=uuid4(), room_id=room_main.id, label=f"T{i}")
        for i in range(1, 5)
    ]
    room_main.tables = tables
    session.add(venue)

    series = NightSeries(
        id=uuid4(),
        organization_id=organization_id,
        name="Wednesday RPG Night",
        timezone=tz_name,
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=2,
        open_weeks=8,
        proposal_close_hours_before=24,
    )
    session.add(series)
    await session.flush()

    tz = ZoneInfo(tz_name)
    today = datetime.now(tz=tz).date()
    days_ahead = (2 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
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

    session.add(
        GameSystem(
            id=uuid4(),
            name="Dungeons & Dragons 5e",
            normalized_name="dungeons and dragons 5e",
        )
    )
    session.add(
        GameSystem(
            id=uuid4(),
            name="Call of Cthulhu",
            normalized_name="call of cthulhu",
        )
    )


async def seed(force: bool = False):
    """Main seed function."""
    async with AsyncSessionLocal() as session:
        existing = await _admin_user(session)

        if existing and not force:
            print("Database already seeded. Use --force to reseed.")
            return

        if force or await _has_partial_seed(session):
            if await _has_partial_seed(session):
                print("Partial seed detected; clearing incomplete data...")
            elif force:
                print("Force reseed: clearing existing data...")
            await clear_data(session)

        print("Seeding database...")

        # =====================================================================
        # 1. USERS
        # =====================================================================
        password_hash = get_password_hash("password123")

        # Super Admin
        admin = User(
            id=uuid4(),
            email="admin@structura-ludis.dev",
            hashed_password=password_hash,
            full_name="Admin Structura",
            global_role=GlobalRole.SUPER_ADMIN,
            locale="en",
            birth_date=date(1985, 3, 15),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )

        # Main Organizer (will be assigned ORGANIZER role for the exhibition)
        organizer = User(
            id=uuid4(),
            email="orga@leidenrpg.nl",
            hashed_password=password_hash,
            full_name="Sanne de Vries",
            global_role=GlobalRole.USER,
            locale="nl",
            birth_date=date(1988, 7, 22),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )

        # Partner staff (will be assigned PARTNER role for specific zones)
        partner_12singes = User(
            id=uuid4(),
            email="partner@spellentafel.nl",
            hashed_password=password_hash,
            full_name="Pieter Jansen",
            global_role=GlobalRole.USER,
            locale="nl",
            birth_date=date(1975, 11, 8),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )

        partner_arkhane = User(
            id=uuid4(),
            email="partner@tafeltop.nl",
            hashed_password=password_hash,
            full_name="Emma Bakker",
            global_role=GlobalRole.USER,
            locale="nl",
            birth_date=date(1979, 4, 30),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )

        # GMs (some affiliated with partners, some independent)
        gm1 = User(
            id=uuid4(),
            email="gm1@example.com",
            hashed_password=password_hash,
            full_name="Tom van Dijk",
            global_role=GlobalRole.USER,
            locale="nl",
            birth_date=date(1982, 9, 12),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )

        gm2 = User(
            id=uuid4(),
            email="gm2@example.com",
            hashed_password=password_hash,
            full_name="Lisa Vermeer",
            global_role=GlobalRole.USER,
            locale="nl",
            birth_date=date(1990, 1, 25),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )

        gm3 = User(
            id=uuid4(),
            email="gm3@example.com",
            hashed_password=password_hash,
            full_name="Mark de Boer",
            global_role=GlobalRole.USER,
            locale="nl",
            birth_date=date(1978, 6, 3),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )

        # Players (12 players for realistic session filling)
        # Varied ages: adults and some teenagers for testing age restrictions
        player_data = [
            ("Anna de Groot", date(1995, 5, 10)),
            ("Bas Smit", date(2000, 8, 22)),
            ("Carla Visser", date(1988, 12, 3)),
            ("Daan Meijer", date(2008, 3, 15)),
            ("Eva Mulder", date(2010, 7, 8)),
            ("Finn Bos", date(1992, 11, 28)),
            ("Greet Hendriks", date(2007, 2, 14)),
            ("Hugo van Leeuwen", date(2009, 9, 5)),
            ("Iris Chen", date(1985, 4, 19)),
            ("Jasper Nguyen", date(1998, 6, 30)),
            ("Kim de Wit", date(2011, 1, 12)),
            ("Luuk Peters", date(1993, 10, 7)),
        ]
        players = [
            User(
                id=uuid4(),
                email=f"player{i}@example.com",
                hashed_password=password_hash,
                full_name=name,
                global_role=GlobalRole.USER,
                locale="nl",
                birth_date=birth_date,
                privacy_accepted_at=datetime.now(timezone.utc),
                email_verified=True,
            )
            for i, (name, birth_date) in enumerate(player_data, 1)
        ]

        all_users = [admin, organizer, partner_12singes, partner_arkhane, gm1, gm2, gm3] + players
        session.add_all(all_users)

        # =====================================================================
        # 2. ORGANIZATIONS & GROUPS
        # =====================================================================
        # Main festival organization
        org_fdj = Organization(
            id=uuid4(),
            name="Leiden RPG Nights",
            slug="leiden-rpg-nights",
            contact_email="info@leidenrpg.nl",
            is_public=True,
        )

        # Partner exhibitor organizations
        org_12singes = Organization(
            id=uuid4(),
            name="Spellentafel Leiden",
            slug="spellentafel-leiden",
            contact_email="partner@spellentafel.nl",
        )

        org_arkhane = Organization(
            id=uuid4(),
            name="Tafeltop Den Haag",
            slug="tafeltop-den-haag",
            contact_email="partner@tafeltop.nl",
        )

        session.add_all([org_fdj, org_12singes, org_arkhane])

        org_admin = User(
            id=uuid4(),
            email="orgadmin@leidenrpg.nl",
            hashed_password=password_hash,
            full_name="Leiden Nights Admin",
            global_role=GlobalRole.USER,
            organization_id=org_fdj.id,
            locale="nl",
            birth_date=date(1990, 1, 1),
            privacy_accepted_at=datetime.now(timezone.utc),
            email_verified=True,
        )
        session.add(org_admin)

        from app.domain.organization.entity import OrganizationMembership

        session.add(
            OrganizationMembership(
                user_id=org_admin.id,
                organization_id=org_fdj.id,
                role=OrganizationMembershipRole.ADMIN.value,
            )
        )
        for gm in (gm1, gm2, gm3):
            session.add(
                OrganizationMembership(
                    user_id=gm.id,
                    organization_id=org_fdj.id,
                    role=OrganizationMembershipRole.GM.value,
                )
            )

        # User groups
        staff_fdj = UserGroup(
            id=uuid4(),
            organization_id=org_fdj.id,
            name="Leiden RPG staff",
            type=UserGroupType.STAFF,
        )

        club_jdr_lyon = UserGroup(
            id=uuid4(),
            organization_id=org_fdj.id,
            name="Leiden RPG Club",
            type=UserGroupType.ASSOCIATION,
        )

        team_12singes = UserGroup(
            id=uuid4(),
            organization_id=org_12singes.id,
            name="Spellentafel team",
            type=UserGroupType.EXHIBITOR,
        )

        team_arkhane = UserGroup(
            id=uuid4(),
            organization_id=org_arkhane.id,
            name="Tafeltop team",
            type=UserGroupType.EXHIBITOR,
        )

        session.add_all([staff_fdj, club_jdr_lyon, team_12singes, team_arkhane])

        # User group memberships
        memberships = [
            # Organizer is owner of staff group
            UserGroupMembership(
                id=uuid4(),
                user_id=organizer.id,
                user_group_id=staff_fdj.id,
                group_role=GroupRole.OWNER,
            ),
            # Partner 12 Singes owns their team
            UserGroupMembership(
                id=uuid4(),
                user_id=partner_12singes.id,
                user_group_id=team_12singes.id,
                group_role=GroupRole.OWNER,
            ),
            # Partner Arkhane owns their team
            UserGroupMembership(
                id=uuid4(),
                user_id=partner_arkhane.id,
                user_group_id=team_arkhane.id,
                group_role=GroupRole.OWNER,
            ),
            # GM1 and GM2 are members of Club JdR Lyon
            UserGroupMembership(
                id=uuid4(),
                user_id=gm1.id,
                user_group_id=club_jdr_lyon.id,
                group_role=GroupRole.MEMBER,
            ),
            UserGroupMembership(
                id=uuid4(),
                user_id=gm2.id,
                user_group_id=club_jdr_lyon.id,
                group_role=GroupRole.MEMBER,
            ),
            # GM3 is member of 12 Singes team (demo GM for publisher)
            UserGroupMembership(
                id=uuid4(),
                user_id=gm3.id,
                user_group_id=team_12singes.id,
                group_role=GroupRole.MEMBER,
            ),
        ]
        session.add_all(memberships)

        # =====================================================================
        # 3. GAME CATEGORIES
        # =====================================================================
        cat_rpg = GameCategory(
            id=uuid4(),
            name="Role-Playing Game",
            slug="rpg",
            name_i18n={"nl": "Rollenspel", "en": "Role-Playing Game"},
        )

        cat_board = GameCategory(
            id=uuid4(),
            name="Board Game",
            slug="board-game",
            name_i18n={"nl": "Bordspel", "en": "Board Game"},
        )

        cat_card = GameCategory(
            id=uuid4(),
            name="Card Game",
            slug="card-game",
            name_i18n={"nl": "Kaartspel", "en": "Card Game"},
        )

        session.add_all([cat_rpg, cat_board, cat_card])

        # =====================================================================
        # 4. GAMES (RPGs from GROG fixtures + board games)
        # Issue #55 - Load RPGs from fixtures file
        # =====================================================================
        fixtures_path = Path(__file__).parent.parent / "fixtures" / "grog_top_100.json"
        rpg_games = []

        if fixtures_path.exists():
            with open(fixtures_path, encoding="utf-8") as f:
                grog_data = json.load(f)

            # Create RPG games from fixtures
            for game_data in grog_data:
                rpg_games.append(Game(
                    id=uuid4(),
                    category_id=cat_rpg.id,
                    title=game_data["title"],
                    external_provider="grog",
                    external_provider_id=game_data["slug"],
                    external_url=game_data.get("url"),
                    publisher=game_data.get("publisher"),
                    description=game_data.get("description"),
                    cover_image_url=game_data.get("cover_image_url"),
                    themes=game_data.get("themes"),
                    complexity=GameComplexity.INTERMEDIATE,
                    min_players=2,
                    max_players=6,
                    last_synced_at=datetime.now(timezone.utc),
                ))
            print(f"  Loaded {len(rpg_games)} RPGs from GROG fixtures")
        else:
            print("  Warning: GROG fixtures not found, using minimal game set")
            # Fallback minimal games if fixtures don't exist
            rpg_games = [
                Game(
                    id=uuid4(),
                    category_id=cat_rpg.id,
                    title="L'Appel de Cthulhu",
                    external_provider="grog",
                    external_provider_id="appel-de-cthulhu",
                    external_url="https://www.legrog.org/jeux/appel-de-cthulhu",
                    publisher="Chaosium / Edge",
                    description="Jeu d'horreur cosmique dans l'univers de H.P. Lovecraft",
                    complexity=GameComplexity.INTERMEDIATE,
                    min_players=2,
                    max_players=6,
                ),
                Game(
                    id=uuid4(),
                    category_id=cat_rpg.id,
                    title="Donjons et Dragons",
                    external_provider="grog",
                    external_provider_id="donjons-et-dragons",
                    external_url="https://www.legrog.org/jeux/donjons-et-dragons",
                    publisher="Wizards of the Coast",
                    description="Le plus célèbre des jeux de rôle heroic fantasy",
                    complexity=GameComplexity.INTERMEDIATE,
                    min_players=3,
                    max_players=7,
                ),
            ]

        # Board Games (not from GROG)
        board_games = [
            Game(
                id=uuid4(),
                category_id=cat_board.id,
                title="Wingspan",
                publisher="Stonemaier Games",
                description="Bird-themed engine-building board game",
                complexity=GameComplexity.INTERMEDIATE,
                min_players=1,
                max_players=5,
            ),
            Game(
                id=uuid4(),
                category_id=cat_board.id,
                title="Catan",
                publisher="Kosmos",
                description="Classic settlement and trade board game",
                complexity=GameComplexity.BEGINNER,
                min_players=3,
                max_players=4,
            ),
        ]

        games = rpg_games + board_games
        session.add_all(games)

        # Map games by slug/title for session creation
        # Using a dict for easy lookup
        games_by_slug = {g.external_provider_id: g for g in rpg_games if g.external_provider_id}
        games_by_title = {g.title: g for g in games}

        # Get specific games for sessions (using slug from fixtures)
        cthulhu = games_by_slug.get("appel-de-cthulhu", rpg_games[0] if rpg_games else None)
        dnd = games_by_slug.get("donjons-et-dragons", rpg_games[1] if len(rpg_games) > 1 else cthulhu)
        penombre = games_by_slug.get("penombre", games_by_title.get("Pénombre", cthulhu))
        malefices = games_by_slug.get("maléfices", games_by_title.get("Maléfices", cthulhu))
        kult = games_by_slug.get("kult", games_by_title.get("Kult", cthulhu))
        starwars = games_by_slug.get("star-wars", games_by_title.get("Star Wars : Le Jeu de Rôle", cthulhu))
        fadingsuns = games_by_slug.get("fading-suns", games_by_title.get("Fading Suns", cthulhu))
        cats = games_by_slug.get("cats-la-mascarade", games_by_title.get("Cats ! La Mascarade", cthulhu))
        wastburg = games_by_slug.get("wastburg", games_by_title.get("Wastburg", cthulhu))
        alien = games_by_slug.get("alien-rpg", games_by_title.get("Alien, le Jeu de Rôle", cthulhu))
        cof = games_by_slug.get("chroniques-oubliees", games_by_title.get("Chroniques Oubliées", cthulhu))
        wingspan = games_by_title.get("Wingspan", board_games[0])
        catan = games_by_title.get("Catan", board_games[1])

        # =====================================================================
        # 5. EXHIBITION - one-off weekend in Leiden (separate from recurring club nights)
        # =====================================================================
        from zoneinfo import ZoneInfo

        ams_tz = ZoneInfo("Europe/Amsterdam")
        event_start = datetime(2026, 6, 12, 10, 0, 0, tzinfo=ams_tz)
        event_end = datetime(2026, 6, 14, 18, 0, 0, tzinfo=ams_tz)

        exhibition = Exhibition(
            id=uuid4(),
            organization_id=org_fdj.id,
            created_by_id=organizer.id,  # Main organizer (#99)
            title="Leiden Tabletop Weekend 2026",
            slug="leiden-tabletop-weekend-2026",
            description="Weekend of board games and RPGs in Leiden",
            title_i18n={
                "nl": "Leiden Tabletop Weekend 2026",
                "en": "Leiden Tabletop Weekend 2026",
            },
            start_date=event_start,
            end_date=event_end,
            location_name="Grotius Centre",
            city="Leiden",
            country_code="NL",
            region="ZUID_HOLLAND",
            timezone="Europe/Amsterdam",
            grace_period_minutes=15,
            requires_registration=True,
            is_registration_open=True,
            primary_language="nl",
            secondary_languages=["en"],
            status=ExhibitionStatus.PUBLISHED,
        )
        session.add(exhibition)

        # =====================================================================
        # 6. SAFETY TOOLS
        # =====================================================================
        safety_tools = [
            SafetyToolEntity(
                id=uuid4(),
                exhibition_id=exhibition.id,
                name="X-Card",
                slug="x-card",
                description="Signal discomfort without explanation",
                name_i18n={"en": "X-Card", "nl": "X-Card"},
                description_i18n={
                    "en": "Allows to signal discomfort without explanation",
                    "nl": "Geef ongemak aan zonder uitleg",
                },
                is_required=False,
                display_order=1,
            ),
            SafetyToolEntity(
                id=uuid4(),
                exhibition_id=exhibition.id,
                name="Lines & Veils",
                slug="lines-veils",
                description="Define hard limits and soft veils",
                name_i18n={"en": "Lines & Veils", "nl": "Lines & Veils"},
                description_i18n={
                    "en": "Define hard limits and what is only suggested",
                    "nl": "Leg harde grenzen en suggesties vast",
                },
                is_required=False,
                display_order=2,
            ),
            SafetyToolEntity(
                id=uuid4(),
                exhibition_id=exhibition.id,
                name="Script Change",
                slug="script-change",
                description="Pause, fast-forward, or rewind the scene",
                name_i18n={"en": "Script Change", "nl": "Script Change"},
                description_i18n={
                    "en": "Pause, fast forward, rewind",
                    "nl": "Pauze, versnel of spoel terug",
                },
                is_required=False,
                display_order=3,
            ),
        ]
        session.add_all(safety_tools)

        # =====================================================================
        # 7. ZONES & TABLES
        # =====================================================================
        zone_rpg = Zone(
            id=uuid4(),
            exhibition_id=exhibition.id,
            name="RPG area",
            name_i18n={"nl": "Rollenspelruimte", "en": "RPG area"},
            type=ZoneType.RPG,
            table_prefix="JdR-",  # Issue #93
            delegated_to_group_id=club_jdr_lyon.id,
            allow_public_proposals=True,  # Public can propose sessions
            moderation_required=True,  # Sessions need moderation
        )

        zone_12singes = Zone(
            id=uuid4(),
            exhibition_id=exhibition.id,
            name="Spellentafel booth",
            name_i18n={"nl": "Spellentafel stand", "en": "Spellentafel booth"},
            type=ZoneType.RPG,
            table_prefix="12S-",  # Issue #93
            delegated_to_group_id=team_12singes.id,
            allow_public_proposals=False,  # Partner-managed zone
            moderation_required=False,  # Partner sessions auto-validated anyway
        )

        zone_board = Zone(
            id=uuid4(),
            exhibition_id=exhibition.id,
            name="Board game area",
            name_i18n={"nl": "Bordspelruimte", "en": "Board game area"},
            type=ZoneType.BOARD_GAME,
            table_prefix="Plateau-",  # Issue #93
            allow_public_proposals=True,  # Public can propose sessions
            moderation_required=True,  # Sessions need moderation
        )

        session.add_all([zone_rpg, zone_12singes, zone_board])

        # =====================================================================
        # 7b. EXHIBITION ROLE ASSIGNMENTS (#99)
        # =====================================================================
        # Assign organizer role for this exhibition
        organizer_role = UserExhibitionRole(
            id=uuid4(),
            user_id=organizer.id,
            exhibition_id=exhibition.id,
            role=ExhibitionRole.ORGANIZER,
        )

        # Assign partner roles with specific zone access
        partner_12singes_role = UserExhibitionRole(
            id=uuid4(),
            user_id=partner_12singes.id,
            exhibition_id=exhibition.id,
            role=ExhibitionRole.PARTNER,
            zone_ids=[str(zone_12singes.id)],
        )

        partner_arkhane_role = UserExhibitionRole(
            id=uuid4(),
            user_id=partner_arkhane.id,
            exhibition_id=exhibition.id,
            role=ExhibitionRole.PARTNER,
            zone_ids=[str(zone_rpg.id)],  # Arkhane manages main RPG area
        )

        session.add_all([organizer_role, partner_12singes_role, partner_arkhane_role])

        # RPG Tables (8 in main area)
        rpg_tables = [
            PhysicalTable(
                id=uuid4(),
                zone_id=zone_rpg.id,
                label=f"JdR-{i}",
                capacity=6,
                status=PhysicalTableStatus.AVAILABLE,
            )
            for i in range(1, 9)
        ]

        # 12 Singes booth tables (3 demo tables)
        singes_tables = [
            PhysicalTable(
                id=uuid4(),
                zone_id=zone_12singes.id,
                label=f"12S-{i}",
                capacity=5,
                status=PhysicalTableStatus.AVAILABLE,
            )
            for i in range(1, 4)
        ]

        # Board Game Tables (12 tables)
        board_tables = [
            PhysicalTable(
                id=uuid4(),
                zone_id=zone_board.id,
                label=f"Plateau-{i}",
                capacity=6,
                status=PhysicalTableStatus.AVAILABLE,
            )
            for i in range(1, 13)
        ]

        session.add_all(rpg_tables + singes_tables + board_tables)

        # =====================================================================
        # 8. TIME SLOTS (now zone-level, Issue #105)
        # Each zone has its own schedule with different time slots
        # Leiden Tabletop Weekend: Fri 12/06 - Sun 14/06 2026
        # =====================================================================
        time_slots = []
        rpg_slots = []  # Keep track of RPG zone slots for session creation
        singes_slots = []  # Keep track of partner booth slots
        board_slots = []  # Keep track of board game slots

        days = [
            (datetime(2026, 6, 12, tzinfo=ams_tz), "Friday"),
            (datetime(2026, 6, 13, tzinfo=ams_tz), "Saturday"),
            (datetime(2026, 6, 14, tzinfo=ams_tz), "Sunday"),
        ]

        for day_offset, (day, day_name) in enumerate(days):
            # === Espace JdR: Classic RPG slots ===
            # Friday: only afternoon (14:00-19:00) and evening
            # Saturday: morning, afternoon, evening
            # Sunday: morning and afternoon only (ends at 18:00)

            if day_offset > 0:  # Saturday and Sunday only
                # Morning: 09:00-13:00, max 240min
                rpg_morning = TimeSlot(
                    id=uuid4(),
                    zone_id=zone_rpg.id,
                    name=f"{day_name} morning",
                    start_time=day.replace(hour=9, minute=0),
                    end_time=day.replace(hour=13, minute=0),
                    max_duration_minutes=240,
                    buffer_time_minutes=15,
                )
                rpg_slots.append(rpg_morning)
                time_slots.append(rpg_morning)

            # Afternoon: 14:00-19:00 (18:00 on Sunday)
            afternoon_end = 18 if day_offset == 2 else 19
            rpg_afternoon = TimeSlot(
                id=uuid4(),
                zone_id=zone_rpg.id,
                name=f"{day_name} afternoon",
                start_time=day.replace(hour=14, minute=0),
                end_time=day.replace(hour=afternoon_end, minute=0),
                max_duration_minutes=240,
                buffer_time_minutes=15,
            )
            rpg_slots.append(rpg_afternoon)
            time_slots.append(rpg_afternoon)

            # Evening: 20:00-01:00, max 300min (Friday and Saturday only)
            if day_offset < 2:
                rpg_evening = TimeSlot(
                    id=uuid4(),
                    zone_id=zone_rpg.id,
                    name=f"{day_name} evening",
                    start_time=day.replace(hour=20, minute=0),
                    end_time=(day + timedelta(days=1)).replace(hour=1, minute=0),
                    max_duration_minutes=300,
                    buffer_time_minutes=15,
                )
                rpg_slots.append(rpg_evening)
                time_slots.append(rpg_evening)

            # === Stand XII Singes: 2 slots per day (demo format) ===
            if day_offset > 0:  # Saturday and Sunday only (no morning on Friday)
                # Morning: 10:00-13:00, max 120min
                singes_morning = TimeSlot(
                    id=uuid4(),
                    zone_id=zone_12singes.id,
                    name=f"{day_name} morning",
                    start_time=day.replace(hour=10, minute=0),
                    end_time=day.replace(hour=13, minute=0),
                    max_duration_minutes=120,
                    buffer_time_minutes=15,
                )
                singes_slots.append(singes_morning)
                time_slots.append(singes_morning)

            # Afternoon: 14:00-18:00, max 120min
            singes_afternoon = TimeSlot(
                id=uuid4(),
                zone_id=zone_12singes.id,
                name=f"{day_name} afternoon",
                start_time=day.replace(hour=14, minute=0),
                end_time=day.replace(hour=18, minute=0),
                max_duration_minutes=120,
                buffer_time_minutes=15,
            )
            singes_slots.append(singes_afternoon)
            time_slots.append(singes_afternoon)

            # === Espace Jeux de Plateau: Short varied slots ===
            if day_offset > 0:  # Saturday and Sunday only
                # Slot 1: 10:00-12:00, max 120min
                board_slot1 = TimeSlot(
                    id=uuid4(),
                    zone_id=zone_board.id,
                    name=f"{day_name} Slot 1",
                    start_time=day.replace(hour=10, minute=0),
                    end_time=day.replace(hour=12, minute=0),
                    max_duration_minutes=120,
                    buffer_time_minutes=15,
                )
                board_slots.append(board_slot1)
                time_slots.append(board_slot1)

            # Slot 2: 14:00-16:00, max 120min
            board_slot2 = TimeSlot(
                id=uuid4(),
                zone_id=zone_board.id,
                name=f"{day_name} Slot 2",
                start_time=day.replace(hour=14, minute=0),
                end_time=day.replace(hour=16, minute=0),
                max_duration_minutes=120,
                buffer_time_minutes=15,
            )
            board_slots.append(board_slot2)
            time_slots.append(board_slot2)

            # Slot 3: 16:30-18:00 (18:00 max on Sunday)
            slot3_end_hour = 18
            slot3_end_minute = 0 if day_offset == 2 else 30
            if day_offset < 2 or True:  # Always add slot 3
                board_slot3 = TimeSlot(
                    id=uuid4(),
                    zone_id=zone_board.id,
                    name=f"{day_name} Slot 3",
                    start_time=day.replace(hour=16, minute=30),
                    end_time=day.replace(hour=slot3_end_hour, minute=slot3_end_minute),
                    max_duration_minutes=90 if day_offset == 2 else 120,
                    buffer_time_minutes=15,
                )
                board_slots.append(board_slot3)
                time_slots.append(board_slot3)

        session.add_all(time_slots)

        # =====================================================================
        # 9. GAME SESSIONS (with realistic player distribution)
        # =====================================================================
        # Helper to get slots based on zone
        # rpg_slots: 7 slots (Fri: afternoon, evening; Sat: morning, afternoon, evening; Sun: morning, afternoon)
        # singes_slots: 5 slots (Fri: afternoon; Sat: morning, afternoon; Sun: morning, afternoon)
        # board_slots: 8 slots (Fri: slot2, slot3; Sat: slot1-3; Sun: slot1-3)
        zone_slots_map = {
            "rpg": rpg_slots,
            "singes": singes_slots,
            "board": board_slots,
        }

        sessions_data = [
            # === VALIDATED - Various fill levels ===
            # Session 0: Cthulhu - 2 players (3 available) - Friday Afternoon
            {
                "game": cthulhu,
                "gm": gm1,
                "title": "Les Masques de Nyarlathotep - Prologue",
                "zone": "rpg",
                "slot_idx": 0,  # Friday Afternoon
                "table": rpg_tables[0],
                "status": SessionStatus.VALIDATED,
                "max_players": 5,
                "safety_tools": ["x-card", "lines-veils"],
                "min_age": 16,
                "language": "nl",
                "players": players[:2],  # Alice, Bob
            },
            # Session 1: D&D - FULL with waitlist - Friday Evening
            {
                "game": dnd,
                "gm": gm2,
                "title": "La Malédiction de Strahd - Chapitre 1",
                "zone": "rpg",
                "slot_idx": 1,  # Friday Evening
                "table": rpg_tables[1],
                "status": SessionStatus.VALIDATED,
                "max_players": 4,
                "safety_tools": ["x-card"],
                "min_age": 12,
                "language": "nl",
                "players": players[:4],  # Alice, Bob, Claire, David
                "waitlist": players[4:6],  # Emma, François
            },
            # Session 2: Alien - Almost full (4/5) - Saturday Morning
            {
                "game": alien,
                "gm": gm1,
                "title": "Chariot of the Gods",
                "zone": "rpg",
                "slot_idx": 2,  # Saturday Morning
                "table": rpg_tables[2],
                "status": SessionStatus.VALIDATED,
                "max_players": 5,
                "safety_tools": ["x-card", "lines-veils", "script-change"],
                "min_age": 16,
                "language": "en",
                "players": players[:4],  # Alice, Bob, Claire, David
            },
            # Session 3: COF - Beginner friendly, half full - Saturday Afternoon
            {
                "game": cof,
                "gm": gm2,
                "title": "Initiation : Le Donjon de Donjons",
                "zone": "rpg",
                "slot_idx": 3,  # Saturday Afternoon
                "table": rpg_tables[3],
                "status": SessionStatus.VALIDATED,
                "max_players": 6,
                "safety_tools": ["x-card"],
                "min_age": 10,
                "language": "nl",
                "is_accessible": True,
                "players": players[4:7],  # Emma, François, Géraldine
            },
            # Session 4: Pénombre - 3 players - Saturday Evening
            {
                "game": penombre,
                "gm": gm1,
                "title": "L'Affaire du Vampire de Düsseldorf",
                "zone": "rpg",
                "slot_idx": 4,  # Saturday Evening
                "table": rpg_tables[4],
                "status": SessionStatus.VALIDATED,
                "max_players": 4,
                "safety_tools": ["x-card", "lines-veils"],
                "min_age": 16,
                "language": "nl",
                "players": players[6:9],  # Géraldine, Hugo, Isabelle
            },
            # Session 5: Maléfices by Arkhane partner - Sunday Morning
            {
                "game": malefices,
                "gm": partner_arkhane,
                "title": "Le Fantôme de l'Opéra",
                "zone": "rpg",
                "slot_idx": 5,  # Sunday Morning
                "table": rpg_tables[5],
                "status": SessionStatus.VALIDATED,
                "max_players": 5,
                "safety_tools": ["x-card"],
                "min_age": 14,
                "language": "nl",
                "players": players[2:5],  # Claire, David, Emma
            },
            # Session 6: Kult - Mature, 2 players - Sunday Morning (different table)
            {
                "game": kult,
                "gm": gm1,
                "title": "Les Portes de l'Illusion",
                "zone": "rpg",
                "slot_idx": 5,  # Sunday Morning
                "table": rpg_tables[6],
                "status": SessionStatus.VALIDATED,
                "max_players": 4,
                "safety_tools": ["x-card", "lines-veils", "script-change"],
                "min_age": 18,
                "language": "nl",
                "players": players[8:10],  # Isabelle, Julien
            },
            # Session 7: Star Wars - Empty (just opened) - Sunday Afternoon
            {
                "game": starwars,
                "gm": gm2,
                "title": "Contrebande sur Tatooine",
                "zone": "rpg",
                "slot_idx": 6,  # Sunday Afternoon
                "table": rpg_tables[7],
                "status": SessionStatus.VALIDATED,
                "max_players": 5,
                "safety_tools": ["x-card"],
                "min_age": 12,
                "language": "nl",
                "players": [],
            },

            # === 12 SINGES BOOTH SESSIONS ===
            # Session 8: Cats - Family friendly, full - Saturday Morning
            {
                "game": cats,
                "gm": gm3,
                "title": "Les Mystères de la Ruelle",
                "zone": "singes",
                "slot_idx": 1,  # Saturday Morning
                "table": singes_tables[0],
                "status": SessionStatus.VALIDATED,
                "max_players": 5,
                "safety_tools": [],
                "min_age": 8,
                "language": "nl",
                "is_accessible": True,
                "group": team_12singes,
                "players": players[:5],  # Full table
            },
            # Session 9: Wastburg - Saturday Afternoon
            {
                "game": wastburg,
                "gm": gm3,
                "title": "Intrigues au Quartier des Tanneurs",
                "zone": "singes",
                "slot_idx": 2,  # Saturday Afternoon
                "table": singes_tables[1],
                "status": SessionStatus.VALIDATED,
                "max_players": 4,
                "safety_tools": ["x-card"],
                "min_age": 14,
                "language": "nl",
                "group": team_12singes,
                "players": players[5:8],  # François, Géraldine, Hugo
            },

            # === IN_PROGRESS SESSION ===
            # Session 10: In progress with checked-in players - Friday Afternoon
            # Note: Only players 8-9 (Isabelle, Julien) to leave players 10-11 (Karine, Lucas) unregistered
            {
                "game": cthulhu,
                "gm": gm1,
                "title": "Campagne de l'horreur",
                "zone": "rpg",
                "slot_idx": 0,  # Friday Afternoon
                "table": rpg_tables[0],
                "status": SessionStatus.IN_PROGRESS,
                "max_players": 4,
                "safety_tools": ["x-card"],
                "min_age": 16,
                "language": "nl",
                "players": players[8:10],  # 2 checked-in players (Isabelle, Julien)
                "checked_in": True,
            },

            # === FINISHED SESSION ===
            {
                "game": dnd,
                "gm": gm2,
                "title": "One-shot terminé",
                "zone": "rpg",
                "slot_idx": 0,  # Friday Afternoon
                "table": rpg_tables[1],
                "status": SessionStatus.FINISHED,
                "max_players": 5,
                "safety_tools": [],
                "min_age": 12,
                "language": "nl",
                "players": [],
            },

            # === CANCELLED SESSION ===
            {
                "game": alien,
                "gm": gm1,
                "title": "Session annulée",
                "zone": "rpg",
                "slot_idx": 3,  # Saturday Afternoon
                "table": rpg_tables[2],
                "status": SessionStatus.CANCELLED,
                "max_players": 5,
                "safety_tools": ["x-card"],
                "min_age": 16,
                "language": "nl",
                "players": [],
            },

            # === DRAFT SESSION ===
            {
                "game": fadingsuns,
                "gm": gm2,
                "title": "Brouillon en cours",
                "zone": "rpg",
                "slot_idx": 6,  # Sunday Afternoon
                "table": None,
                "status": SessionStatus.DRAFT,
                "max_players": 5,
                "safety_tools": ["x-card"],
                "min_age": 14,
                "language": "nl",
                "players": [],
            },

            # === BOARD GAME SESSIONS ===
            {
                "game": wingspan,
                "gm": organizer,
                "title": "Découverte Wingspan",
                "zone": "board",
                "slot_idx": 2,  # Saturday Slot 1
                "table": board_tables[0],
                "status": SessionStatus.VALIDATED,
                "max_players": 4,
                "safety_tools": [],
                "min_age": 10,
                "language": "nl",
                "players": players[0:3],  # Alice, Bob, Claire
            },
            {
                "game": catan,
                "gm": organizer,
                "title": "Tournoi Catan - Qualifications",
                "zone": "board",
                "slot_idx": 3,  # Saturday Slot 2
                "table": board_tables[1],
                "status": SessionStatus.VALIDATED,
                "max_players": 4,
                "safety_tools": [],
                "min_age": 8,
                "language": "nl",
                "players": players[3:6],  # David, Emma, François
                "waitlist": [players[6]],  # Géraldine on waitlist
            },
        ]

        game_sessions = []
        for data in sessions_data:
            # Get the correct time slot from the zone-specific array (#105)
            zone_slots = zone_slots_map[data["zone"]]
            ts = zone_slots[data["slot_idx"]]
            gs = GameSession(
                id=uuid4(),
                exhibition_id=exhibition.id,
                time_slot_id=ts.id,
                game_id=data["game"].id,
                physical_table_id=data["table"].id if data["table"] else None,
                provided_by_group_id=data.get("group", club_jdr_lyon if data["game"].category_id == cat_rpg.id else None).id if data.get("group") or data["game"].category_id == cat_rpg.id else None,
                created_by_user_id=data["gm"].id,
                title=data["title"],
                description=f"Session: {data['game'].title}",
                language=data["language"],
                min_age=data["min_age"],
                max_players_count=data["max_players"],
                safety_tools=data["safety_tools"],
                is_accessible_disability=data.get("is_accessible", False),
                status=data["status"],
                scheduled_start=ts.start_time,
                scheduled_end=ts.start_time + timedelta(hours=3),
            )

            if data.get("checked_in"):
                gs.gm_checked_in_at = datetime.now(timezone.utc)
                gs.actual_start = datetime.now(timezone.utc)

            game_sessions.append(gs)
            session.add(gs)

            # Create bookings for players
            for player in data.get("players", []):
                status = BookingStatus.CHECKED_IN if data.get("checked_in") else BookingStatus.CONFIRMED
                session.add(Booking(
                    id=uuid4(),
                    game_session_id=gs.id,
                    user_id=player.id,
                    role=ParticipantRole.PLAYER,
                    status=status,
                    checked_in_at=datetime.now(timezone.utc) if data.get("checked_in") else None,
                ))

            # Create waitlist bookings
            for player in data.get("waitlist", []):
                session.add(Booking(
                    id=uuid4(),
                    game_session_id=gs.id,
                    user_id=player.id,
                    role=ParticipantRole.PLAYER,
                    status=BookingStatus.WAITING_LIST,
                ))

        # =====================================================================
        # 10. EXHIBITION REGISTRATIONS (Issue #77)
        # - All GMs must be registered
        # - Players with sessions must be registered
        # - Players 10-11 (Karine, Lucas) have no sessions and stay unregistered
        # =====================================================================
        # GMs registration
        for gm in [gm1, gm2, gm3]:
            session.add(ExhibitionRegistration(
                id=uuid4(),
                user_id=gm.id,
                exhibition_id=exhibition.id,
            ))

        # Players with sessions: players 0-9 (indices 0 to 9)
        # Players 10-11 (Karine, Lucas) have no sessions and are not registered
        for player in players[:10]:
            session.add(ExhibitionRegistration(
                id=uuid4(),
                user_id=player.id,
                exhibition_id=exhibition.id,
            ))

        # =====================================================================
        # 11. CLUB NIGHTS (recurring evenings — separate from exhibition)
        # =====================================================================
        await seed_club_nights(session, org_fdj.id, "Europe/Amsterdam")

        await session.commit()

        # Summary
        print("=" * 60)
        print("Database seeded successfully!")
        print("=" * 60)
        print("\nTest accounts (password: password123):")
        print(f"  Super Admin:  admin@structura-ludis.dev")
        print(f"  Org Admin:    orgadmin@leidenrpg.nl (Leiden RPG Nights)")
        print(f"  Organizer:    orga@leidenrpg.nl")
        print(f"  Partner:      partner@spellentafel.nl, partner@tafeltop.nl")
        print(f"  GMs:          gm1@example.com, gm2@example.com, gm3@example.com")
        print(f"  Players:      player1@example.com ... player12@example.com")
        print(f"\nExhibition: {exhibition.title}")
        print(f"  Dates: 12-14 June 2026")
        print(f"  Venue: {exhibition.location_name}, {exhibition.city}, NL")
        print(f"  - {len(games)} games ({len([g for g in games if g.category_id == cat_rpg.id])} RPGs)")
        print(f"  - {len(game_sessions)} game sessions")
        print(f"  - {len(rpg_tables)} RPG tables + {len(singes_tables)} booth tables + {len(board_tables)} board game tables")
        print(f"  - {len(time_slots)} time slots")
        print(f"  - 13 exhibition registrations (3 GMs + 10 players)")
        print(f"  - 2 unregistered players (Kim, Luuk)")
        print(f"\nClub nights: organisation {org_fdj.name}")
        print(f"  - Venue Grotius Centre (4 tables), weekly Wednesday series + next occurrence")
        print("=" * 60)


if __name__ == "__main__":
    force = "--force" in sys.argv
    asyncio.run(seed(force=force))
