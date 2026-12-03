import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4

from app.domain.organization.entity import Organization
from app.domain.organization.slugify import allocate_unique_slug
from app.services.organization import OrganizationService


@pytest.mark.asyncio
async def test_allocate_unique_slug_unchanged_when_free(db_session: AsyncSession) -> None:
    slug = await allocate_unique_slug(db_session, "Unique Club Name")
    assert slug == "unique-club-name"


@pytest.mark.asyncio
async def test_allocate_unique_slug_suffix_on_collision(
    db_session: AsyncSession,
) -> None:
    db_session.add(
        Organization(
            id=uuid4(),
            name="Other",
            slug="my-club",
        )
    )
    await db_session.commit()

    slug = await allocate_unique_slug(db_session, "My Club")
    assert slug == "my-club-2"


@pytest.mark.asyncio
async def test_set_display_name_keeps_slug_when_unique(
    db_session: AsyncSession,
) -> None:
    org = Organization(id=uuid4(), name="Old", slug="old-club")
    db_session.add(org)
    await db_session.commit()

    svc = OrganizationService(db_session)
    await svc.set_display_name(org, "New Name")
    assert org.name == "New Name"
    assert org.slug == "new-name"