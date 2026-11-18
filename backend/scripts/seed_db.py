"""
Development fixtures for Structura Ludis (club nights focus).

Usage:
    docker compose exec sl-api python -m scripts.seed_db
    docker compose exec sl-api python -m scripts.seed_db --force

Test accounts (password: password123):
    Super Admin:  admin@structura-ludis.dev
    Org admin:    orgadmin@leidenrpg.nl
    GM:           gm1@example.com
    Player:       player1@example.com
"""
import asyncio
import sys
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import delete, select

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.domain.models import (
    User,
    Organization,
    OrganizationMembership,
    GameCategory,
    Game,
    Venue,
    Room,
    RoomTable,
    NightSeries,
    NightOccurrence,
    GameSystem,
)
from app.domain.shared.entity import (
    GlobalRole,
    GameComplexity,
    NightSeriesFrequency,
    NightOccurrenceStatus,
    OrganizationMembershipRole,
)
from scripts.seed_club_nights import seed_club_nights

PWD = get_password_hash("password123")


async def clear_data(session):
    print("Clearing existing data...")
    from app.domain.night.entity import NightBooking, NightTable

    for model in (
        NightBooking,
        NightTable,
        NightOccurrence,
        NightSeries,
        GameSystem,
        RoomTable,
        Room,
        Venue,
        OrganizationMembership,
        Game,
        GameCategory,
        Organization,
        User,
    ):
        await session.execute(delete(model))
    await session.commit()


async def _admin_user(session):
    result = await session.execute(select(User).filter_by(email="admin@structura-ludis.dev"))
    return result.scalar_one_or_none()


async def seed(force: bool = False):
    async with AsyncSessionLocal() as session:
        if await _admin_user(session) and not force:
            print("Database already seeded. Use --force to reseed.")
            return

        if force:
            await clear_data(session)

        admin = User(
            id=uuid4(),
            email="admin@structura-ludis.dev",
            hashed_password=PWD,
            full_name="Super Admin",
            global_role=GlobalRole.SUPER_ADMIN,
            email_verified=True,
            privacy_accepted_at=datetime.now(timezone.utc),
        )
        org = Organization(
            id=uuid4(),
            name="Leiden RPG Nights",
            slug="leiden-rpg-nights",
            contact_email="info@leidenrpg.nl",
            is_public=True,
        )
        org_admin = User(
            id=uuid4(),
            email="orgadmin@leidenrpg.nl",
            hashed_password=PWD,
            full_name="Leiden Org Admin",
            global_role=GlobalRole.USER,
            email_verified=True,
            privacy_accepted_at=datetime.now(timezone.utc),
        )
        gm = User(
            id=uuid4(),
            email="gm1@example.com",
            hashed_password=PWD,
            full_name="Game Master",
            global_role=GlobalRole.USER,
            email_verified=True,
            privacy_accepted_at=datetime.now(timezone.utc),
        )
        player = User(
            id=uuid4(),
            email="player1@example.com",
            hashed_password=PWD,
            full_name="Player One",
            global_role=GlobalRole.USER,
            email_verified=True,
            birth_date=datetime(1995, 1, 1).date(),
            privacy_accepted_at=datetime.now(timezone.utc),
        )

        session.add_all([admin, org, org_admin, gm, player])
        await session.flush()

        session.add_all(
            [
                OrganizationMembership(
                    id=uuid4(),
                    user_id=org_admin.id,
                    organization_id=org.id,
                    role=OrganizationMembershipRole.ADMIN.value,
                ),
                OrganizationMembership(
                    id=uuid4(),
                    user_id=gm.id,
                    organization_id=org.id,
                    role=OrganizationMembershipRole.GM.value,
                ),
                OrganizationMembership(
                    id=uuid4(),
                    user_id=player.id,
                    organization_id=org.id,
                    role=OrganizationMembershipRole.MEMBER.value,
                ),
            ]
        )

        cat = GameCategory(
            id=uuid4(),
            name="Role-playing game",
            slug="rpg",
        )
        session.add(cat)
        await session.flush()
        session.add(
            Game(
                id=uuid4(),
                category_id=cat.id,
                title="Sample RPG",
                complexity=GameComplexity.INTERMEDIATE,
                min_players=2,
                max_players=6,
                external_provider="manual",
            )
        )

        await seed_club_nights(session, org.id, "Europe/Amsterdam")
        await session.commit()

        print("Database seeded (club nights). Password for all accounts: password123")


if __name__ == "__main__":
    asyncio.run(seed(force="--force" in sys.argv))