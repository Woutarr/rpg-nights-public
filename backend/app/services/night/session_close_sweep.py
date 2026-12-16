"""Reconcile night table status from confirmed payments and occurrence end time."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightBooking, NightOccurrence, NightSeries, NightTable
from app.domain.organization.entity import Organization
from app.domain.shared.entity import NightBookingStatus, NightTableStatus


def compute_session_close_status(
    *,
    ends_at: datetime,
    now_utc: datetime,
    confirmed_paid: list[bool],
    player_payments_enabled: bool = True,
) -> str:
    """Return table status from confirmed settlements (paid or no-show) and night end."""
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)

    night_ended = ends_at <= now_utc

    if not player_payments_enabled:
        if night_ended:
            return NightTableStatus.COMPLETED.value
        return NightTableStatus.PUBLISHED.value

    if not confirmed_paid:
        if night_ended:
            return NightTableStatus.COMPLETED.value
        return NightTableStatus.PUBLISHED.value

    if all(confirmed_paid):
        return NightTableStatus.COMPLETED.value

    if night_ended:
        return NightTableStatus.SESSION_COMPLETED.value

    return NightTableStatus.PUBLISHED.value


async def _confirmed_settled_flags(
    db: AsyncSession, night_table_id: UUID
) -> list[bool]:
    result = await db.execute(
        select(NightBooking.paid, NightBooking.no_show).where(
            NightBooking.night_table_id == night_table_id,
            NightBooking.status == NightBookingStatus.CONFIRMED.value,
        )
    )
    return [bool(paid) or bool(no_show) for paid, no_show in result.all()]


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
        select(
            NightTable,
            NightOccurrence,
            NightSeries.organization_id,
            NightSeries.player_payments_enabled,
        )
        .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
        .join(NightSeries, NightOccurrence.series_id == NightSeries.id)
        .join(Organization, NightSeries.organization_id == Organization.id)
        .where(
            Organization.archived_at.is_(None),
            NightTable.status.in_(eligible),
            NightTable.occurrence_id.isnot(None),
        )
    )
    if night_table_id is not None:
        query = query.where(NightTable.id == night_table_id)

    updated = 0
    for table, occ, org_id, player_payments_enabled in (await db.execute(query)).all():
        settled_flags = await _confirmed_settled_flags(db, table.id)
        old_status = table.status
        target = compute_session_close_status(
            ends_at=occ.ends_at,
            now_utc=now_utc,
            confirmed_paid=settled_flags,
            player_payments_enabled=bool(player_payments_enabled),
        )
        if table.status != target:
            table.status = target
            updated += 1
            from app.services.night.session_audit import record_table_status_audit

            await record_table_status_audit(
                db,
                organization_id=org_id,
                table=table,
                occurrence=occ,
                old_status=old_status,
                new_status=target,
                actor_id=None,
            )

    if updated and commit:
        await db.commit()
    return updated