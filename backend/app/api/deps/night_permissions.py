"""Permissions for club night tables."""
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightTable
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from app.services.organization_membership import HOST_ROLES, OrganizationMembershipService


async def assert_can_host_tables_for_org(
    user: User, organization_id: UUID, db: AsyncSession
) -> None:
    svc = OrganizationMembershipService(db)
    await svc.assert_can_host_night_for_org(user, organization_id)


async def assert_can_create_night_table(
    user: User, db: AsyncSession, occurrence_id: Optional[UUID] = None
) -> None:
    svc = OrganizationMembershipService(db)
    if occurrence_id is not None:
        from app.services.night_service import NightService

        service = NightService(db)
        occ = await service._get_occurrence(occurrence_id)
        await svc.assert_can_host_night_for_org(user, occ.series.organization_id)
        return
    host_ids = await svc.user_org_ids(user.id, HOST_ROLES)
    if not host_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not allowed to host club night tables",
        )


async def assert_can_edit_night_table(
    user: User, table: NightTable, db: AsyncSession
) -> None:
    if user.global_role == GlobalRole.SUPER_ADMIN:
        return
    if table.created_by_user_id == user.id:
        return
    from app.services.night.co_gm_service import NightCoGmService

    if await NightCoGmService(db).is_accepted_co_gm(user.id, table.id):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You cannot edit this table",
    )


def assert_can_cancel_night_table(user: User, table: NightTable) -> None:
    from app.domain.shared.entity import NightTableStatus

    if table.status not in (
        NightTableStatus.DRAFT.value,
        NightTableStatus.PUBLISHED.value,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This table cannot be cancelled",
        )
    if user.global_role == GlobalRole.SUPER_ADMIN:
        return
    if table.created_by_user_id == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You cannot cancel this table",
    )


async def is_platform_admin(user: User, db: AsyncSession) -> bool:
    if user.global_role == GlobalRole.SUPER_ADMIN:
        return True
    svc = OrganizationMembershipService(db)
    return await svc.has_any_org_admin(user)