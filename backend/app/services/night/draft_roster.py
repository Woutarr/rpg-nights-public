"""Draft roster validation for club night tables."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.organization.entity import OrganizationMembership
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.domain.user.entity import User


def assert_user_may_join_sessions(user: User) -> None:
    if user.global_role == GlobalRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="super_admin_cannot_join_sessions",
        )


def assert_user_may_host_sessions(user: User) -> None:
    if user.global_role == GlobalRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="super_admin_cannot_host_sessions",
        )


def _user_meets_age_bounds(
    user: User,
    min_age: Optional[int],
    max_age: Optional[int] = None,
) -> bool:
    from app.services.night.age_policy import user_meets_table_age

    ok, _ = user_meets_table_age(user, min_age=min_age, max_age=max_age)
    return ok


async def _org_member_user_ids(db: AsyncSession, organization_id: UUID) -> set[UUID]:
    roles = {
        OrganizationMembershipRole.MEMBER.value,
        OrganizationMembershipRole.GM.value,
        OrganizationMembershipRole.ADMIN.value,
    }
    result = await db.execute(
        select(OrganizationMembership.user_id).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.role.in_(roles),
        )
    )
    return {row[0] for row in result.all()}


async def validate_draft_roster_user_ids(
    db: AsyncSession,
    *,
    organization_id: UUID,
    host_user_id: UUID,
    min_age: Optional[int],
    user_ids: list[UUID],
    max_age: Optional[int] = None,
) -> list[UUID]:
    """Return deduplicated valid roster ids in request order."""
    seen: set[UUID] = set()
    ordered: list[UUID] = []
    for uid in user_ids:
        if uid in seen:
            continue
        if uid == host_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Host cannot be on the draft roster",
            )
        seen.add(uid)
        ordered.append(uid)

    if not ordered:
        return []

    members = await _org_member_user_ids(db, organization_id)
    result = await db.execute(select(User).where(User.id.in_(ordered)))
    users_by_id = {u.id: u for u in result.scalars().all()}

    for uid in ordered:
        if uid not in members:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User {uid} is not an eligible organisation member",
            )
        user = users_by_id.get(uid)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User {uid} not found",
            )
        assert_user_may_join_sessions(user)
        if not _user_meets_age_bounds(user, min_age, max_age):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User {uid} does not meet the age limits for this table",
            )
    return ordered


async def list_eligible_table_players(
    db: AsyncSession,
    *,
    organization_id: UUID,
    host_user_id: UUID,
    min_age: Optional[int] = None,
    max_age: Optional[int] = None,
) -> list[tuple[UUID, str]]:
    members = await _org_member_user_ids(db, organization_id)
    members.discard(host_user_id)
    if not members:
        return []
    result = await db.execute(select(User).where(User.id.in_(members)))
    rows: list[tuple[UUID, str]] = []
    for user in result.scalars().all():
        if user.global_role == GlobalRole.SUPER_ADMIN:
            continue
        if not _user_meets_age_bounds(user, min_age, max_age):
            continue
        rows.append((user.id, user.full_name or user.email))
    rows.sort(key=lambda r: r[1].lower())
    return rows


def roster_ids_from_json(raw: object) -> list[UUID]:
    if not raw or not isinstance(raw, list):
        return []
    out: list[UUID] = []
    for item in raw:
        if isinstance(item, UUID):
            out.append(item)
        elif isinstance(item, str):
            out.append(UUID(item))
    return out


def roster_ids_to_json(user_ids: list[UUID]) -> list[str]:
    return [str(uid) for uid in user_ids]