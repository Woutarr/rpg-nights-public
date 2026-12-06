"""Venue table max players vs session capacity."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightTable, RoomTable
from app.domain.shared.entity import NightTableStatus


async def get_room_table_max_players(
    db: AsyncSession, room_table_id: UUID
) -> int:
    rt = await db.get(RoomTable, room_table_id)
    if rt is None:
        raise HTTPException(status_code=404, detail="Room table not found")
    return rt.max_players


async def assert_session_max_players_within_venue(
    db: AsyncSession,
    *,
    room_table_id: Optional[UUID],
    max_players: Optional[int],
) -> None:
    if room_table_id is None or max_players is None:
        return
    cap = await get_room_table_max_players(db, room_table_id)
    if max_players > cap:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"max_players cannot exceed venue table limit ({cap})",
        )


async def assert_room_table_cap_can_lower(
    db: AsyncSession,
    room_table: RoomTable,
    new_max: int,
) -> None:
    active = (
        NightTableStatus.DRAFT.value,
        NightTableStatus.PUBLISHED.value,
    )
    result = await db.execute(
        select(func.max(NightTable.max_players)).where(
            NightTable.room_table_id == room_table.id,
            NightTable.status.in_(active),
            NightTable.max_players.is_not(None),
        )
    )
    peak = result.scalar()
    if peak is not None and new_max < peak:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A draft or published session on this table requires "
                f"at least {peak} players"
            ),
        )