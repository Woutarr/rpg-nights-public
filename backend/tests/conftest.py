"""
Test fixtures and configuration.
"""
from collections.abc import AsyncGenerator
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import get_db
from app.domain.models import Base
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.main import app

TEST_DATABASE_URL = settings.DATABASE_URL


@pytest.fixture
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    legacy_tables = [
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

    async with test_engine.begin() as conn:
        for table in legacy_tables:
            await conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session() as session:
        yield session
        await session.rollback()

    async with test_engine.begin() as conn:
        for table in [
            "night_bookings",
            "night_tables",
            "night_occurrences",
            "night_series",
            "game_system_aliases",
            "game_systems",
            "room_tables",
            "rooms",
            "venues",
            "organization_memberships",
            "games",
            "game_categories",
            "media",
            "audit_logs",
            "users",
            "org_message_runs",
            "org_message_schedules",
            "org_discord_webhooks",
            "org_channel_integrations",
            "whatsapp_auth_keys",
            "organizations",
        ]:
            try:
                await conn.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
            except Exception:
                pass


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