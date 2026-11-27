"""Read-only organisation stats for the admin dashboard."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightBooking, NightOccurrence, NightSeries, NightTable
from app.domain.organization.entity import OrganizationMembership
from app.domain.shared.entity import NightBookingStatus, NightTableStatus


async def get_organization_admin_stats(db: AsyncSession, organization_id: UUID) -> dict:
    now = datetime.now(timezone.utc)

    member_count = (
        await db.execute(
            select(func.count(OrganizationMembership.id)).where(
                OrganizationMembership.organization_id == organization_id
            )
        )
    ).scalar() or 0

    upcoming_nights = (
        await db.execute(
            select(func.count(NightOccurrence.id))
            .join(NightSeries, NightSeries.id == NightOccurrence.series_id)
            .where(
                NightSeries.organization_id == organization_id,
                NightOccurrence.starts_at >= now,
            )
        )
    ).scalar() or 0

    published_subq = (
        select(NightTable.id, NightTable.max_players)
        .join(NightOccurrence, NightOccurrence.id == NightTable.occurrence_id)
        .join(NightSeries, NightSeries.id == NightOccurrence.series_id)
        .where(
            NightSeries.organization_id == organization_id,
            NightTable.status == NightTableStatus.PUBLISHED.value,
            NightOccurrence.starts_at >= now,
        )
    )
    published_rows = (await db.execute(published_subq)).all()
    published_tables = len(published_rows)

    table_ids = [row[0] for row in published_rows]
    open_seats = 0
    if table_ids:
        booking_counts = await db.execute(
            select(NightBooking.night_table_id, func.count(NightBooking.id))
            .where(
                NightBooking.night_table_id.in_(table_ids),
                NightBooking.status == NightBookingStatus.CONFIRMED.value,
            )
            .group_by(NightBooking.night_table_id)
        )
        confirmed_by_table = {row[0]: row[1] for row in booking_counts.fetchall()}
        for table_id, max_players in published_rows:
            if max_players is None:
                continue
            confirmed = confirmed_by_table.get(table_id, 0)
            open_seats += max(0, max_players - confirmed)

    return {
        "member_count": member_count,
        "upcoming_nights": upcoming_nights,
        "published_tables": published_tables,
        "open_seats": open_seats,
    }