"""
Test fixtures and configuration.
"""
from collections.abc import AsyncGenerator
from datetime import datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from tests.db_guard import assert_safe_to_reset, ensure_test_database, resolve_test_database_url

# Point this process at the test database before the app engine is created.
# Otherwise drop_all runs against structura_ludis and deletes the login accounts.
TEST_DATABASE_URL = resolve_test_database_url(settings.DATABASE_URL)
settings.DATABASE_URL = TEST_DATABASE_URL

from app.core.database import get_db
from app.domain.models import Base
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.main import app


@pytest.fixture(autouse=True)
def default_superadmin_mfa_off(monkeypatch):
    """Local tests skip superadmin MFA unless a test overrides this."""
    monkeypatch.setattr(settings, "SUPERADMIN_MFA_REQUIRED", False)


@pytest.fixture(scope="session")
def test_database_ready() -> str:
    ensure_test_database(TEST_DATABASE_URL)
    return TEST_DATABASE_URL


LEGACY_TABLES = [
    "notifications",
    "moderation_comments",
    "bookings",
    "game_sessions",
    "exhibition_registrations",
    "user_exhibition_roles",
    "safety_tools",
    "time_slots",
    "physical_tables",
    "zones",
    "event_requests",
    "exhibitions",
    "group_permissions",
    "user_group_memberships",
    "user_groups",
]


@pytest.fixture(scope="session")
def test_schema(test_database_ready: str) -> None:
    """Create the test schema once per session instead of once per test.

    Runs in its own event loop so it does not tie the engine to a loop
    that the per-test fixtures would later use.
    """
    import asyncio

    async def _reset() -> None:
        assert_safe_to_reset(test_database_ready)
        engine = create_async_engine(test_database_ready)
        try:
            async with engine.begin() as conn:
                for table in LEGACY_TABLES:
                    await conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
                await conn.run_sync(Base.metadata.drop_all)
                await conn.run_sync(Base.metadata.create_all)
        finally:
            await engine.dispose()

    asyncio.run(_reset())


@pytest.fixture
async def test_engine(test_schema, test_database_ready: str):
    assert_safe_to_reset(test_database_ready)
    engine = create_async_engine(test_database_ready)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Session with every table emptied first, so each test starts clean.

    One TRUNCATE for all tables is much cheaper than dropping and
    recreating the schema for every test.
    """
    table_names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    async with test_engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))

    async_session = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session() as session:
        yield session
        await session.rollback()


@pytest.fixture(autouse=True)
def _background_sessions_use_test_engine(request, monkeypatch):
    """Point code that opens its own session (background email tasks, email log)
    at the per-test engine.

    The app-wide engine pools asyncpg connections across tests, and each test runs
    on its own event loop, which intermittently fails with
    "another operation is in progress".
    """
    if "db_session" not in request.fixturenames:
        return
    engine = request.getfixturevalue("test_engine")
    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    monkeypatch.setattr(
        "app.services.night.notifications.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr(
        "app.services.email_log_service.AsyncSessionLocal", session_factory
    )


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
async def night_venue(db_session: AsyncSession, test_organization: dict) -> dict:
    from app.domain.night.entity import Room, RoomTable, Venue

    org_id = UUID(test_organization["id"])
    venue = Venue(
        id=uuid4(),
        organization_id=org_id,
        name="Community Hall",
        address="Main 1",
    )
    room = Room(id=uuid4(), venue_id=venue.id, name="Basement")
    venue.rooms = [room]
    table = RoomTable(id=uuid4(), room_id=room.id, label="T1")
    room.tables = [table]
    db_session.add(venue)
    await db_session.commit()
    return {
        "organization_id": str(org_id),
        "venue_id": str(venue.id),
        "room_id": str(room.id),
        "room_table_id": str(table.id),
    }


@pytest.fixture
async def night_stack(db_session: AsyncSession, night_venue: dict) -> dict:
    from app.domain.night.entity import NightOccurrence, NightSeries
    from app.domain.shared.entity import (
        NightOccurrenceStatus,
        NightSeriesFrequency,
    )

    tz = ZoneInfo("Europe/Amsterdam")
    now_local = datetime.now(tz=tz)
    days_ahead = (2 - now_local.date().weekday()) % 7
    night = now_local.date() + timedelta(days=days_ahead)
    start = datetime(night.year, night.month, night.day, 19, 0, tzinfo=tz)
    if start <= now_local:
        night = night + timedelta(days=7)
        start = datetime(night.year, night.month, night.day, 19, 0, tzinfo=tz)
    end = start + timedelta(hours=4)
    series = NightSeries(
        id=uuid4(),
        organization_id=UUID(night_venue["organization_id"]),
        name="Wednesday RPG",
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=2,
    )
    db_session.add(series)
    await db_session.flush()
    occ = NightOccurrence(
        id=uuid4(),
        series_id=series.id,
        starts_at=start.astimezone(ZoneInfo("UTC")),
        ends_at=end.astimezone(ZoneInfo("UTC")),
        status=NightOccurrenceStatus.SCHEDULED.value,
    )
    db_session.add(occ)
    await db_session.commit()
    return {
        **night_venue,
        "series_id": str(series.id),
        "occurrence_id": str(occ.id),
        "occurrence_start": start,
    }


@pytest.fixture
async def test_organization(db_session: AsyncSession) -> dict:
    from app.domain.organization.entity import Organization

    org = Organization(
        id=uuid4(),
        name="Test Organisation",
        slug="test-org",
        contact_email="test@example.com",
        is_public=True,
    )
    db_session.add(org)
    await db_session.commit()
    await db_session.refresh(org)
    return {"id": str(org.id), "name": org.name, "slug": org.slug}


@pytest.fixture
async def test_user(db_session: AsyncSession) -> dict:
    from app.domain.user.entity import User

    user = User(
        id=uuid4(),
        email="testuser@example.com",
        hashed_password="hashed_test_password",
        full_name="Test User",
        global_role=GlobalRole.USER,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return {"id": str(user.id), "email": user.email, "global_role": str(user.global_role)}


@pytest.fixture
async def test_organizer(db_session: AsyncSession, test_organization: dict) -> dict:
    """Org ADMIN membership used as generic authenticated staff user in tests."""
    from app.domain.organization.entity import OrganizationMembership
    from app.domain.user.entity import User

    org_uuid = UUID(test_organization["id"])
    user = User(
        id=uuid4(),
        email="organizer@example.com",
        hashed_password="hashed_test_password",
        full_name="Org Admin User",
        global_role=GlobalRole.USER,
        organization_id=org_uuid,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=user.id,
            organization_id=org_uuid,
            role=OrganizationMembershipRole.ADMIN.value,
        )
    )
    await db_session.commit()
    await db_session.refresh(user)
    return {
        "id": str(user.id),
        "user_id": str(user.id),
        "email": user.email,
        "global_role": str(user.global_role),
        "organization_id": test_organization["id"],
    }


@pytest.fixture
async def test_org_admin(db_session: AsyncSession, test_organization: dict) -> dict:
    from app.domain.organization.entity import OrganizationMembership
    from app.domain.user.entity import User

    org_uuid = UUID(test_organization["id"])
    user = User(
        id=uuid4(),
        email="orgadmin@example.com",
        hashed_password="hashed_test_password",
        full_name="Org Admin",
        global_role=GlobalRole.USER,
        organization_id=org_uuid,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=user.id,
            organization_id=org_uuid,
            role=OrganizationMembershipRole.ADMIN.value,
        )
    )
    await db_session.commit()
    await db_session.refresh(user)
    return {
        "id": str(user.id),
        "email": user.email,
        "organization_id": test_organization["id"],
    }


@pytest.fixture
async def second_test_user(db_session: AsyncSession) -> dict:
    from app.domain.user.entity import User

    user = User(
        id=uuid4(),
        email="testuser2@example.com",
        hashed_password="hashed_test_password",
        full_name="Second Test User",
        global_role=GlobalRole.USER,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return {"id": str(user.id), "email": user.email, "global_role": str(user.global_role)}


@pytest.fixture
async def third_test_user(db_session: AsyncSession) -> dict:
    from app.domain.user.entity import User

    user = User(
        id=uuid4(),
        email="testuser3@example.com",
        hashed_password="hashed_test_password",
        full_name="Third Test User",
        global_role=GlobalRole.USER,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return {"id": str(user.id), "email": user.email, "global_role": str(user.global_role)}


@pytest.fixture
async def test_super_admin(db_session: AsyncSession) -> dict:
    from app.domain.user.entity import User

    user = User(
        id=uuid4(),
        email="superadmin@example.com",
        hashed_password="hashed_test_password",
        full_name="Super Admin",
        global_role=GlobalRole.SUPER_ADMIN,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return {"id": str(user.id), "email": user.email, "global_role": str(user.global_role)}


@pytest.fixture
async def auth_client(
    db_session: AsyncSession, test_organizer: dict
) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": test_organizer["id"]},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
async def admin_client(
    db_session: AsyncSession, test_super_admin: dict
) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": test_super_admin["id"]},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
async def org_admin_client(
    db_session: AsyncSession, test_organizer: dict
) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-User-ID": test_organizer["id"]},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()