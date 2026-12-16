"""Series start date and series deletion."""
from datetime import date, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightOccurrence, NightSeries, NightTable
from app.domain.night.schemas import NightSeriesUpdate, NightTableCreate
from app.services.night_service import NightService
from tests.api.v1.test_night import _as_gm
from tests.api.v1.test_series_schedule_conflict import _weekly_series_create

TZ = ZoneInfo("Europe/Amsterdam")


async def _publish_table(service, db, night_stack, user_id):
    gm = await _as_gm(db, user_id, night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    return await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="Existing",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=(start - timedelta(days=1)).astimezone(ZoneInfo("UTC")),
    )


async def _local_dates(db: AsyncSession, series_id: UUID) -> list[date]:
    rows = await db.execute(
        select(NightOccurrence.starts_at)
        .where(NightOccurrence.series_id == series_id)
        .order_by(NightOccurrence.starts_at)
    )
    return [r.astimezone(TZ).date() for r in rows.scalars().all()]


@pytest.mark.asyncio
async def test_start_date_defaults_to_today(
    db_session: AsyncSession, test_organization: dict
):
    service = NightService(db_session)
    series = await service.create_series(
        _weekly_series_create(test_organization["id"])
    )
    from datetime import datetime

    assert series.starts_on == datetime.now(tz=TZ).date()


@pytest.mark.asyncio
async def test_no_nights_before_start_date(
    db_session: AsyncSession, test_organization: dict
):
    service = NightService(db_session)
    start_on = date.today() + timedelta(days=40)
    data = _weekly_series_create(test_organization["id"]).model_copy(
        update={"starts_on": start_on}
    )
    series = await service.create_series(data)
    dates = await _local_dates(db_session, series.id)
    assert dates and min(dates) >= start_on


@pytest.mark.asyncio
async def test_moving_start_later_keeps_nights_with_tables(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    series_id = UUID(night_stack["series_id"])
    await _publish_table(service, db_session, night_stack, test_user["id"])
    await service.materialize_open_occurrences(series_id)
    booked_date = night_stack["occurrence_start"].date()
    new_start = booked_date + timedelta(days=30)

    await service.update_series(series_id, NightSeriesUpdate(starts_on=new_start))

    dates = await _local_dates(db_session, series_id)
    assert booked_date in dates
    assert all(d >= new_start for d in dates if d != booked_date)
    rows = await service.list_series_occurrences_admin(series_id)
    assert booked_date in [o.starts_at.astimezone(TZ).date() for o, _ in rows]
    series = await db_session.get(NightSeries, series_id)
    occ = await db_session.get(NightOccurrence, UUID(night_stack["occurrence_id"]))
    from datetime import datetime

    assert service.is_occurrence_player_visible(
        series, occ, datetime.now(tz=ZoneInfo("UTC")), "Europe/Amsterdam"
    )


@pytest.mark.asyncio
async def test_delete_unused_series_removes_it(
    db_session: AsyncSession, night_stack: dict
):
    service = NightService(db_session)
    series_id = UUID(night_stack["series_id"])
    preview = await service.series_deletion_preview(series_id)
    assert preview.permanent is True
    await service.delete_series(series_id)
    found = await db_session.execute(
        select(NightSeries.id).where(NightSeries.id == series_id)
    )
    assert found.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_delete_used_series_cancels_upcoming_and_hides_it(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    series_id = UUID(night_stack["series_id"])
    table = await _publish_table(service, db_session, night_stack, test_user["id"])
    service.consume_email_tasks()

    preview = await service.series_deletion_preview(series_id)
    assert (preview.permanent, preview.upcoming_table_count) == (False, 1)

    await service.delete_series(series_id)

    refreshed = await db_session.get(NightTable, table.id)
    assert refreshed.status == "CANCELLED"
    series = await db_session.get(NightSeries, series_id)
    assert series.deleted_at is not None
    assert await service.list_series() == []
    assert await _local_dates(db_session, series_id) == [
        night_stack["occurrence_start"].date()
    ]
    kinds = [t["kind"] for t in service.consume_email_tasks()]
    assert "series_cancelled_gm" in kinds
    with pytest.raises(HTTPException) as exc:
        await service.update_series(series_id, NightSeriesUpdate(name="x"))
    assert exc.value.status_code == 404
    with pytest.raises(HTTPException):
        await service.restore_occurrence(UUID(night_stack["occurrence_id"]))


@pytest.mark.asyncio
async def test_deleted_series_no_longer_conflicts(
    db_session: AsyncSession, night_stack: dict, test_user: dict
):
    service = NightService(db_session)
    await _publish_table(service, db_session, night_stack, test_user["id"])
    await service.delete_series(UUID(night_stack["series_id"]))
    created = await service.create_series(
        _weekly_series_create(
            night_stack["organization_id"],
            name="Replacement",
            room_table_ids=[UUID(night_stack["room_table_id"])],
        )
    )
    assert created.id is not None


@pytest.mark.asyncio
async def test_delete_series_endpoint_requires_org_admin(
    client, night_stack: dict, test_user: dict, test_org_admin: dict
):
    url = f"/api/v1/nights/series/{night_stack['series_id']}"
    denied = await client.delete(url, headers={"X-User-ID": test_user["id"]})
    assert denied.status_code == 403
    headers = {"X-User-ID": test_org_admin["id"]}
    preview = await client.get(f"{url}/deletion-preview", headers=headers)
    assert preview.status_code == 200
    assert preview.json()["permanent"] is True
    deleted = await client.delete(url, headers=headers)
    assert deleted.status_code == 204
