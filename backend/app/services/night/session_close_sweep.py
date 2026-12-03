"""Reconcile night table status from confirmed payments and occurrence end time."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightBooking, NightOccurrence, NightTable
from app.domain.shared.entity import NightBookingStatus, NightTableStatus


def compute_session_close_status(
    *,
    ends_at: datetime,
    now_utc: datetime,
    confirmed_paid: list[bool],
) -> str:
    """Return the status a table should have given payments and whether the night ended."""
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)

    night_ended = ends_at <= now_utc

    if not confirmed_paid:
        if night_ended:
            return NightTableStatus.COMPLETED.value
        return NightTableStatus.PUBLISHED.value

    if all(confirmed_paid):
        return NightTableStatus.COMPLETED.value

    if night_ended:
        return NightTableStatus.SESSION_COMPLETED.value

    return NightTableStatus.PUBLISHED.value


async def _confirmed_paid_flags(
    db: AsyncSession, night_table_id: UUID
) -> list[bool]:
    result = await db.execute(
        select(NightBooking.paid).where(
            NightBooking.night_table_id == night_table_id,
            NightBooking.status == NightBookingStatus.CONFIRMED.value,
        )
    )
    return [bool(row[0]) for row in result.all()]


async def reconcile_session_close_status(
    db: AsyncSession,
    *,
    now_utc: datetime | None = None,
    night_table_id: UUID | None = None,
    commit: bool = True,
) -> int:
    """Align table status with payments and occurrence end. Returns rows updated."""
    now_utc = now_utc or datetime.now(tz=timezone.utc)
    eligible = (
        NightTableStatus.PUBLISHED.value,
        NightTableStatus.SESSION_COMPLETED.value,
        NightTableStatus.COMPLETED.value,
    )

    query = (
        select(NightTable, NightOccurrence)
        .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
        .where(
            NightTable.status.in_(eligible),
            NightTable.occurrence_id.isnot(None),
        )
    )
    if night_table_id is not None:
        query = query.where(NightTable.id == night_table_id)

    updated = 0
    for table, occ in (await db.execute(query)).all():
        paid_flags = await _confirmed_paid_flags(db, table.id)
        target = compute_session_close_status(
            ends_at=occ.ends_at,
            now_utc=now_utc,
            confirmed_paid=paid_flags,
        )
        if table.status != target:
            table.status = target
            updated += 1

    if updated and commit:
        await db.commit()
    return updated