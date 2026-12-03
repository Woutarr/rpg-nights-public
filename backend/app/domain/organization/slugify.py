"""Derive URL slugs from organisation display names."""
from __future__ import annotations

import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.organization.entity import Organization
from app.domain.organization.reserved_slugs import RESERVED_ORGANIZATION_SLUGS

_SLUG_PATTERN = re.compile(r"^[a-z0-9-]+$")


def slugify_organization_name(name: str) -> str:
    """Turn a display name into a lowercase hyphenated slug (max 100 chars)."""
    normalized = name.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized)
    slug = re.sub(r"-+", "-", slug).strip("-")
    if not slug:
        slug = "org"
    return slug[:100]


def _slug_usable(slug: str) -> bool:
    if not slug or not _SLUG_PATTERN.match(slug):
        return False
    return slug not in RESERVED_ORGANIZATION_SLUGS


async def allocate_unique_slug(
    db: AsyncSession,
    base_name: str,
    *,
    exclude_organization_id: UUID | None = None,
) -> str:
    """Pick a unique, non-reserved slug from a name (adds -2, -3, … on collision)."""
    base = slugify_organization_name(base_name)
    if not _slug_usable(base):
        base = f"{base}-club" if base else "org-club"
        base = base[:100]

    candidate = base
    suffix = 2
    while True:
        query = select(Organization.id).where(Organization.slug == candidate)
        if exclude_organization_id is not None:
            query = query.where(Organization.id != exclude_organization_id)
        taken = await db.execute(query)
        if taken.scalar_one_or_none() is None and _slug_usable(candidate):
            return candidate
        stem = base[: max(1, 100 - len(str(suffix)) - 1)].rstrip("-")
        candidate = f"{stem}-{suffix}"
        suffix += 1