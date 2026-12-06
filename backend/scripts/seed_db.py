"""
Development fixtures for Structura Ludis (club nights focus).

Usage:
    docker compose exec sl-api python -m scripts.seed_db
    docker compose exec sl-api python -m scripts.seed_db --force

If fixtures are already loaded, a normal run plants scenario tables on the next
open club night when that night is still empty (existing nights are unchanged).

Test accounts (password: password123):
    Super Admin:  admin@structura-ludis.dev

    Leiden RPG Nights (leiden-rpg-nights):
        Org admin: orgadmin@leidenrpg.nl
        GMs:       gm1@example.com … gm7@example.com
        Players:   player1@example.com … player21@example.com

    Haagse Spelavond (haagse-spelavond):
        Org admin: orgadmin@haagsespelavond.nl
        GMs:       gm1@haagsespelavond.nl … gm6@haagsespelavond.nl
        Players:   player1@haagsespelavond.nl … player14@haagsespelavond.nl

    De Besloten Kelder (besloten-kelder, private / not listed publicly):
        Org admin: orgadmin@beslotenkelder.nl
        GMs:       gm1@beslotenkelder.nl … gm6@beslotenkelder.nl
        Players:   player1@beslotenkelder.nl … player14@beslotenkelder.nl

Upcoming nights include empty tables, partly filled tables, and tables that
were full until a player cancelled today (last_full_at is set to seed time).
"""
import asyncio
import sys
from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import delete, select

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.domain.gm_credit.entity import (
    GmCreditLedgerEntry,
    GmCreditRedemption,
    GmCreditStore,
)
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
    OrganizationMembershipRole,
)
from scripts.seed_club_nights import (
    roll_forward_next_week,
    seed_game_systems,
    seed_hague_nights,
    seed_leiden_nights,
    seed_private_org_nights,
)

PWD = get_password_hash("password123")
ADULT_BIRTH_DATE = date(1994, 3, 12)


async def clear_data(session):
    print("Clearing existing data...")
    from app.domain.media.entity import AuditLog, Media
    from app.domain.night.entity import NightBooking, NightResourceBlock, NightTable

    for model in (
        AuditLog,
        GmCreditRedemption,
        GmCreditLedgerEntry,
        GmCreditStore,
        NightBooking,
        NightTable,
        NightResourceBlock,
        NightOccurrence,
        NightSeries,
        Media,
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


def _user(email: str, full_name: str, *, super_admin: bool = False) -> User:
    return User(
        id=uuid4(),
        email=email,
        hashed_password=PWD,
        full_name=full_name,
        global_role=GlobalRole.SUPER_ADMIN if super_admin else GlobalRole.USER,
        email_verified=True,
        birth_date=None if super_admin else ADULT_BIRTH_DATE,
        privacy_accepted_at=datetime.now(timezone.utc),
    )


def _membership(
    user_id: UUID,
    organization_id: UUID,
    role: OrganizationMembershipRole,
    *,
    can_collect_payments: bool = False,
):
    return OrganizationMembership(
        id=uuid4(),
        user_id=user_id,
        organization_id=organization_id,
        role=role.value,
        can_collect_payments=can_collect_payments,
    )


async def seed(force: bool = False):
    async with AsyncSessionLocal() as session:
        if await _admin_user(session) and not force:
            print("Database already seeded. Rolling forward next open club week if needed...")
            await roll_forward_next_week(session)
            await session.commit()
            print("Done. Use --force to reseed from scratch.")
            return

        if force:
            await clear_data(session)

        admin = _user("admin@structura-ludis.dev", "Super Admin", super_admin=True)
        leiden = Organization(
            id=uuid4(),
            name="Leiden RPG Nights",
            slug="leiden-rpg-nights",
            contact_email="info@leidenrpg.nl",
            is_public=True,
            gm_credits_enabled=True,
            gm_credit_per_session=1,
        )
        hague = Organization(
            id=uuid4(),
            name="Haagse Spelavond",
            slug="haagse-spelavond",
            contact_email="info@haagsespelavond.nl",
            is_public=True,
            gm_credits_enabled=True,
            gm_credit_per_session=1,
        )
        private_club = Organization(
            id=uuid4(),
            name="De Besloten Kelder",
            slug="besloten-kelder",
            contact_email="info@beslotenkelder.nl",
            is_public=False,
            gm_credits_enabled=True,
            gm_credit_per_session=1,
        )

        leiden_admin = _user("orgadmin@leidenrpg.nl", "Leiden Org Admin")
        leiden_gms = [
            _user(f"gm{i}@example.com", f"Leiden GM {i}") for i in range(1, 8)
        ]
        leiden_players = [
            _user(f"player{i}@example.com", f"Leiden Player {i}") for i in range(1, 22)
        ]

        hague_admin = _user("orgadmin@haagsespelavond.nl", "Haagse Org Admin")
        hague_gms = [
            _user(f"gm{i}@haagsespelavond.nl", f"Haagse GM {i}") for i in range(1, 7)
        ]
        hague_players = [
            _user(f"player{i}@haagsespelavond.nl", f"Haagse Player {i}")
            for i in range(1, 15)
        ]

        private_admin = _user("orgadmin@beslotenkelder.nl", "Kelder Org Admin")
        private_gms = [
            _user(f"gm{i}@beslotenkelder.nl", f"Kelder GM {i}") for i in range(1, 7)
        ]
        private_players = [
            _user(f"player{i}@beslotenkelder.nl", f"Kelder Player {i}")
            for i in range(1, 15)
        ]

        session.add_all(
            [
                admin,
                leiden,
                hague,
                private_club,
                leiden_admin,
                hague_admin,
                private_admin,
                *leiden_gms,
                *leiden_players,
                *hague_gms,
                *hague_players,
                *private_gms,
                *private_players,
            ]
        )
        await session.flush()

        session.add_all(
            [
                _membership(leiden_admin.id, leiden.id, OrganizationMembershipRole.ADMIN),
                _membership(hague_admin.id, hague.id, OrganizationMembershipRole.ADMIN),
                _membership(
                    private_admin.id, private_club.id, OrganizationMembershipRole.ADMIN
                ),
                _membership(
                    leiden_gms[0].id,
                    leiden.id,
                    OrganizationMembershipRole.GM,
                    can_collect_payments=True,
                ),
                *[
                    _membership(gm.id, leiden.id, OrganizationMembershipRole.GM)
                    for gm in leiden_gms[1:]
                ],
                *[
                    _membership(player.id, leiden.id, OrganizationMembershipRole.MEMBER)
                    for player in leiden_players
                ],
                *[
                    _membership(gm.id, hague.id, OrganizationMembershipRole.GM)
                    for gm in hague_gms
                ],
                *[
                    _membership(player.id, hague.id, OrganizationMembershipRole.MEMBER)
                    for player in hague_players
                ],
                _membership(
                    private_gms[0].id,
                    private_club.id,
                    OrganizationMembershipRole.GM,
                    can_collect_payments=True,
                ),
                *[
                    _membership(gm.id, private_club.id, OrganizationMembershipRole.GM)
                    for gm in private_gms[1:]
                ],
                *[
                    _membership(player.id, private_club.id, OrganizationMembershipRole.MEMBER)
                    for player in private_players
                ],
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

        session.add_all(
            [
                GmCreditStore(
                    organization_id=leiden.id,
                    name="Local game shop",
                    url="https://www.example-gameshop.nl",
                ),
                GmCreditStore(
                    organization_id=hague.id,
                    name="Spelwinkel Den Haag",
                    url="https://www.example-gameshop.nl",
                ),
                GmCreditStore(
                    organization_id=private_club.id,
                    name="Kelder credits shop",
                    url="https://www.example-gameshop.nl",
                ),
            ]
        )

        systems = await seed_game_systems(session)
        await seed_leiden_nights(
            session,
            leiden.id,
            gm_ids=[gm.id for gm in leiden_gms],
            player_ids=[player.id for player in leiden_players],
            past_player_ids=[
                *[player.id for player in leiden_players],
                leiden_admin.id,
            ],
            systems=systems,
            org_admin_user_id=leiden_admin.id,
        )
        await seed_hague_nights(
            session,
            hague.id,
            gm_ids=[gm.id for gm in hague_gms],
            player_ids=[player.id for player in hague_players],
            past_player_ids=[
                *[player.id for player in hague_players],
                hague_admin.id,
            ],
            systems=systems,
            org_admin_user_id=hague_admin.id,
        )
        await seed_private_org_nights(
            session,
            private_club.id,
            gm_ids=[gm.id for gm in private_gms],
            player_ids=[player.id for player in private_players],
            past_player_ids=[
                *[player.id for player in private_players],
                private_admin.id,
            ],
            systems=systems,
            org_admin_user_id=private_admin.id,
        )
        await session.commit()

        print("Database seeded (club nights). Password for all accounts: password123")
        print("Leiden RPG Nights: orgadmin@leidenrpg.nl")
        print("Haagse Spelavond:  orgadmin@haagsespelavond.nl")
        print("De Besloten Kelder (private): orgadmin@beslotenkelder.nl")
        print(f"Game systems: {len(systems)}")
        print(
            "Tables: two venues per org (max 3 physical tables per room), "
            "occupancy samples, draft/cancelled, two past nights with GM credit "
            "ledger and redemption history, session event audit logs, plus a second "
            "18+ series per org with venue/room/table closures on that night."
        )


if __name__ == "__main__":
    asyncio.run(seed(force="--force" in sys.argv))
