"""Detect overlapping series schedules and apply spot-closure resolutions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import (
    NightOccurrence,
    NightResourceBlock,
    NightSeries,
    NightSeriesSpotClosure,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.night.schemas import NightResourceBlockCreate
from app.domain.shared.entity import NightOccurrenceStatus, NightTableStatus
from app.services.night.recurrence import (
    iter_recurrence_dates_for_series,
    occurrence_bounds_for_date,
)
from app.services.night.resource_block_service import NightResourceBlockService
from app.services.night.series_locations import batch_series_room_table_ids

HORIZON_MONTHS = 12
SCHEDULE_LOCATION_FIELDS = frozenset(
    {
        "name",
        "local_start_time",
        "local_end_time",
        "frequency",
        "weekday",
        "day_of_month",
        "occurs_on",
        "starts_on",
        "week_of_month",
        "room_table_ids",
    }
)


@dataclass(frozen=True)
class TablePath:
    room_table_id: UUID
    room_id: UUID
    venue_id: UUID
    label: str
    venue_name: str
    room_name: str


@dataclass(frozen=True)
class ResourceSpot:
    venue_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    room_table_id: Optional[UUID] = None
    label: str = ""

    def table_ids(self, paths: dict[UUID, TablePath]) -> set[UUID]:
        if self.room_table_id is not None:
            return {self.room_table_id}
        if self.room_id is not None:
            return {
                p.room_table_id
                for p in paths.values()
                if p.room_id == self.room_id
            }
        if self.venue_id is not None:
            return {
                p.room_table_id
                for p in paths.values()
                if p.venue_id == self.venue_id
            }
        return set()


def times_overlap(
    start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime
) -> bool:
    return start_a < end_b and end_a > start_b


def series_snapshot(
    series: NightSeries,
    *,
    room_table_ids: Optional[list[UUID]] | str = "__unset__",
    overrides: Optional[dict] = None,
) -> NightSeries:
    """Lightweight copy for what-if conflict checks."""
    data = {
        "organization_id": series.organization_id,
        "name": series.name,
        "local_start_time": series.local_start_time,
        "local_end_time": series.local_end_time,
        "frequency": series.frequency,
        "weekday": series.weekday,
        "day_of_month": series.day_of_month,
        "occurs_on": series.occurs_on,
        "starts_on": series.starts_on,
        "week_of_month": series.week_of_month,
        "locations_restricted": series.locations_restricted,
    }
    if overrides:
        data.update(overrides)
    snap = NightSeries(**data)
    snap.id = series.id
    if room_table_ids != "__unset__":
        if room_table_ids is None:
            snap.locations_restricted = False
            snap._grant_ids = None  # type: ignore[attr-defined]
        else:
            snap.locations_restricted = True
            snap._grant_ids = list(room_table_ids)  # type: ignore[attr-defined]
    else:
        snap._grant_ids = "__series__"  # type: ignore[attr-defined]
    return snap


async def load_org_table_paths(
    db: AsyncSession, organization_id: UUID
) -> dict[UUID, TablePath]:
    result = await db.execute(
        select(
            RoomTable.id,
            RoomTable.label,
            Room.id,
            Room.name,
            Venue.id,
            Venue.name,
        )
        .join(Room, RoomTable.room_id == Room.id)
        .join(Venue, Room.venue_id == Venue.id)
        .where(Venue.organization_id == organization_id)
    )
    out: dict[UUID, TablePath] = {}
    for rt_id, label, room_id, room_name, venue_id, venue_name in result.all():
        out[rt_id] = TablePath(
            room_table_id=rt_id,
            room_id=room_id,
            venue_id=venue_id,
            label=label,
            venue_name=venue_name,
            room_name=room_name,
        )
    return out


async def base_table_ids_for_series(
    db: AsyncSession,
    series: NightSeries,
    paths: dict[UUID, TablePath],
    grant_cache: dict[UUID, list[UUID]],
) -> set[UUID]:
    grant_override = getattr(series, "_grant_ids", "__series__")
    if grant_override == "__series__":
        if not series.locations_restricted:
            return set(paths.keys())
        return set(grant_cache.get(series.id, []))
    if grant_override is None:
        return set(paths.keys())
    return set(grant_override)


def expand_closure_to_tables(
    closure: NightSeriesSpotClosure, paths: dict[UUID, TablePath]
) -> set[UUID]:
    spot = ResourceSpot(
        venue_id=closure.venue_id,
        room_id=closure.room_id,
        room_table_id=closure.room_table_id,
    )
    return spot.table_ids(paths)


def tables_yielded_between(
    closures: list[NightSeriesSpotClosure],
    yielding_id: UUID,
    kept_id: UUID,
    paths: dict[UUID, TablePath],
) -> set[UUID]:
    removed: set[UUID] = set()
    for c in closures:
        if c.yielding_series_id == yielding_id and c.kept_series_id == kept_id:
            removed |= expand_closure_to_tables(c, paths)
    return removed


def collapse_shared_tables_to_spots(
    shared: set[UUID], paths: dict[UUID, TablePath]
) -> list[ResourceSpot]:
    """Prefer venue/room when every table under them is shared."""
    if not shared:
        return []
    by_venue: dict[UUID, set[UUID]] = {}
    by_room: dict[UUID, set[UUID]] = {}
    for tid in shared:
        p = paths.get(tid)
        if p is None:
            continue
        by_venue.setdefault(p.venue_id, set()).add(tid)
        by_room.setdefault(p.room_id, set()).add(tid)

    covered: set[UUID] = set()
    spots: list[ResourceSpot] = []

    for venue_id, tables in by_venue.items():
        all_in_venue = {p.room_table_id for p in paths.values() if p.venue_id == venue_id}
        if tables == all_in_venue and all_in_venue:
            sample = paths[next(iter(tables))]
            spots.append(
                ResourceSpot(
                    venue_id=venue_id,
                    label=f"{sample.venue_name} (venue)",
                )
            )
            covered |= tables

    remaining = shared - covered
    by_room_remaining: dict[UUID, set[UUID]] = {}
    for tid in remaining:
        p = paths[tid]
        by_room_remaining.setdefault(p.room_id, set()).add(tid)

    for room_id, tables in by_room_remaining.items():
        all_in_room = {p.room_table_id for p in paths.values() if p.room_id == room_id}
        if tables == all_in_room and all_in_room:
            sample = paths[next(iter(tables))]
            spots.append(
                ResourceSpot(
                    room_id=room_id,
                    label=f"{sample.room_name} (room)",
                )
            )
            covered |= tables

    for tid in sorted(shared - covered, key=str):
        p = paths[tid]
        spots.append(
            ResourceSpot(
                room_table_id=tid,
                label=f"{p.venue_name} / {p.room_name} / {p.label}",
            )
        )
    return spots


async def blocked_tables_on_occurrence(
    db: AsyncSession, occurrence_id: UUID
) -> set[UUID]:
    block_svc = NightResourceBlockService(db)
    venue_ids, room_ids, room_table_ids = await block_svc.blocked_resource_ids(
        occurrence_id
    )
    out = set(room_table_ids)
    for p in (await load_org_table_paths_from_occurrence(db, occurrence_id)).values():
        if p.venue_id in venue_ids or p.room_id in room_ids:
            out.add(p.room_table_id)
    return out


async def load_org_table_paths_from_occurrence(
    db: AsyncSession, occurrence_id: UUID
) -> dict[UUID, TablePath]:
    occ = await db.get(NightOccurrence, occurrence_id)
    if occ is None:
        return {}
    series = await db.get(NightSeries, occ.series_id)
    if series is None:
        return {}
    return await load_org_table_paths(db, series.organization_id)


async def occurrence_for_series_start(
    db: AsyncSession, series_id: UUID, starts_at: datetime
) -> Optional[NightOccurrence]:
    result = await db.execute(
        select(NightOccurrence).where(
            NightOccurrence.series_id == series_id,
            NightOccurrence.starts_at == starts_at,
            NightOccurrence.status == NightOccurrenceStatus.SCHEDULED.value,
        )
    )
    return result.scalar_one_or_none()


async def sessions_on_spots_for_occurrence(
    db: AsyncSession,
    occurrence_id: UUID,
    spots: list[ResourceSpot],
    paths: dict[UUID, TablePath],
) -> list[dict]:
    if not spots:
        return []
    table_targets: set[UUID] = set()
    venue_ids: set[UUID] = set()
    room_ids: set[UUID] = set()
    for spot in spots:
        table_targets |= spot.table_ids(paths)
        if spot.venue_id:
            venue_ids.add(spot.venue_id)
        if spot.room_id:
            room_ids.add(spot.room_id)

    occ = await db.get(NightOccurrence, occurrence_id)
    if occ is None:
        return []
    result = await db.execute(
        select(NightTable).where(
            NightTable.occurrence_id == occurrence_id,
            NightTable.status.in_(
                [NightTableStatus.DRAFT.value, NightTableStatus.PUBLISHED.value]
            ),
            NightTable.room_table_id.isnot(None),
        )
    )
    previews: list[dict] = []
    for table in result.scalars().all():
        assert table.room_table_id is not None
        p = paths.get(table.room_table_id)
        if p is None:
            continue
        matches = (
            table.room_table_id in table_targets
            or p.room_id in room_ids
            or p.venue_id in venue_ids
        )
        if not matches:
            continue
        previews.append(
            {
                "night_table_id": str(table.id),
                "title": table.title,
                "occurrence_starts_at": occ.starts_at.isoformat(),
            }
        )
    return previews


def iter_series_occurrence_windows(
    series: NightSeries,
    tz_name: str,
    range_start: date,
    range_end: date,
) -> list[tuple[date, datetime, datetime]]:
    windows: list[tuple[date, datetime, datetime]] = []
    for local_date in iter_recurrence_dates_for_series(series, range_start, range_end):
        starts, ends = occurrence_bounds_for_date(
            tz_name,
            local_date,
            series.local_start_time,
            series.local_end_time,
        )
        windows.append((local_date, starts, ends))
    return windows


async def find_conflicts_for_candidate(
    db: AsyncSession,
    candidate: NightSeries,
    *,
    closures: Optional[list[NightSeriesSpotClosure]] = None,
) -> list[dict]:
    org_id = candidate.organization_id
    from app.domain.organization.entity import Organization

    org = await db.get(Organization, org_id)
    tz_name = org.timezone if org else "Europe/Amsterdam"

    paths = await load_org_table_paths(db, org_id)
    if not paths:
        return []

    all_series = await db.execute(
        select(NightSeries).where(
            NightSeries.organization_id == org_id,
            NightSeries.deleted_at.is_(None),
        )
    )
    others = [
        s for s in all_series.scalars().all() if candidate.id is None or s.id != candidate.id
    ]

    if closures is None:
        closure_rows = await db.execute(
            select(NightSeriesSpotClosure)
            .join(NightSeries, NightSeries.id == NightSeriesSpotClosure.yielding_series_id)
            .where(NightSeries.organization_id == org_id)
        )
        closures = list(closure_rows.scalars().all())

    grant_cache = await batch_series_room_table_ids(
        db, {s.id for s in others} | ({candidate.id} if candidate.id else set())
    )

    today = datetime.now(tz=ZoneInfo("UTC")).astimezone(ZoneInfo(tz_name)).date()
    range_end = today + timedelta(days=31 * HORIZON_MONTHS)

    cand_windows = iter_series_occurrence_windows(candidate, tz_name, today, range_end)
    cand_base = await base_table_ids_for_series(db, candidate, paths, grant_cache)

    conflicts: list[dict] = []
    for other in others:
        other_windows = iter_series_occurrence_windows(other, tz_name, today, range_end)
        shared_dates: set[date] = set()
        colliding_pairs: list[tuple[datetime, datetime, datetime, datetime]] = []

        for _, c_start, c_end in cand_windows:
            for _, o_start, o_end in other_windows:
                if times_overlap(c_start, c_end, o_start, o_end):
                    colliding_pairs.append((c_start, c_end, o_start, o_end))
                    shared_dates.add(c_start.astimezone(ZoneInfo(tz_name)).date())
                    shared_dates.add(o_start.astimezone(ZoneInfo(tz_name)).date())

        if not colliding_pairs:
            continue

        other_base = await base_table_ids_for_series(db, other, paths, grant_cache)
        cand_eff = cand_base - tables_yielded_between(
            closures, candidate.id, other.id, paths
        )
        other_eff = other_base - tables_yielded_between(
            closures, other.id, candidate.id, paths
        )
        shared_tables = cand_eff & other_eff

        if not shared_tables:
            continue

        still_shared: set[UUID] = set()
        for c_start, c_end, o_start, o_end in colliding_pairs:
            occ_c = await occurrence_for_series_start(db, candidate.id, c_start)
            occ_o = await occurrence_for_series_start(db, other.id, o_start)
            blocked_c: set[UUID] = set()
            blocked_o: set[UUID] = set()
            if occ_c:
                blocked_c = await blocked_tables_on_occurrence(db, occ_c.id)
            if occ_o:
                blocked_o = await blocked_tables_on_occurrence(db, occ_o.id)
            for tid in shared_tables:
                if tid in blocked_c or tid in blocked_o:
                    continue
                still_shared.add(tid)

        if not still_shared:
            continue

        spots = collapse_shared_tables_to_spots(still_shared, paths)
        cancel_own: list[dict] = []
        cancel_other: list[dict] = []
        for c_start, c_end, o_start, o_end in colliding_pairs:
            occ_c = await occurrence_for_series_start(db, candidate.id, c_start)
            occ_o = await occurrence_for_series_start(db, other.id, o_start)
            if occ_c:
                cancel_own.extend(
                    await sessions_on_spots_for_occurrence(
                        db, occ_c.id, spots, paths
                    )
                )
            if occ_o:
                cancel_other.extend(
                    await sessions_on_spots_for_occurrence(
                        db, occ_o.id, spots, paths
                    )
                )

        def dedupe_previews(items: list[dict]) -> list[dict]:
            seen: set[str] = set()
            out: list[dict] = []
            for item in items:
                key = item["night_table_id"]
                if key in seen:
                    continue
                seen.add(key)
                out.append(item)
            return out

        conflicts.append(
            {
                "other_series_id": str(other.id),
                "other_series_name": other.name,
                "shared_spots": [
                    {
                        "venue_id": str(s.venue_id) if s.venue_id else None,
                        "room_id": str(s.room_id) if s.room_id else None,
                        "room_table_id": str(s.room_table_id)
                        if s.room_table_id
                        else None,
                        "label": s.label,
                    }
                    for s in spots
                ],
                "colliding_dates": sorted(shared_dates),
                "sessions_cancelled_if_close_own": dedupe_previews(cancel_own),
                "sessions_cancelled_if_close_other": dedupe_previews(cancel_other),
            }
        )
    return conflicts


def json_ready_conflicts(conflicts: list[dict]) -> list[dict]:
    out: list[dict] = []
    for c in conflicts:
        row = dict(c)
        dates = row.get("colliding_dates") or []
        row["colliding_dates"] = [
            d.isoformat() if isinstance(d, date) else str(d) for d in dates
        ]
        out.append(row)
    return out


def raise_conflict_http(conflicts: list[dict]) -> None:
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"conflicts": json_ready_conflicts(conflicts)},
    )


async def load_closures_for_org(
    db: AsyncSession, organization_id: UUID
) -> list[NightSeriesSpotClosure]:
    result = await db.execute(
        select(NightSeriesSpotClosure)
        .join(NightSeries, NightSeries.id == NightSeriesSpotClosure.yielding_series_id)
        .where(NightSeries.organization_id == organization_id)
    )
    return list(result.scalars().all())


async def prune_obsolete_closures_for_series(
    db: AsyncSession, series: NightSeries, tz_name: str
) -> None:
    """Remove spot closures between pairs that no longer collide."""
    org_id = series.organization_id
    closures = await load_closures_for_org(db, org_id)
    relevant = [
        c
        for c in closures
        if c.yielding_series_id == series.id or c.kept_series_id == series.id
    ]
    if not relevant:
        return
    paths = await load_org_table_paths(db, org_id)
    grant_cache = await batch_series_room_table_ids(
        db, {c.yielding_series_id for c in relevant}
        | {c.kept_series_id for c in relevant}
    )
    today = datetime.now(tz=ZoneInfo("UTC")).astimezone(ZoneInfo(tz_name)).date()
    range_end = today + timedelta(days=31 * HORIZON_MONTHS)

    for closure in relevant:
        yielding = await db.get(NightSeries, closure.yielding_series_id)
        kept = await db.get(NightSeries, closure.kept_series_id)
        if yielding is None or kept is None:
            continue
        y_win = iter_series_occurrence_windows(yielding, tz_name, today, range_end)
        k_win = iter_series_occurrence_windows(kept, tz_name, today, range_end)
        any_overlap = False
        for _, ys, ye in y_win:
            for _, ks, ke in k_win:
                if times_overlap(ys, ye, ks, ke):
                    y_base = await base_table_ids_for_series(
                        db, yielding, paths, grant_cache
                    )
                    k_base = await base_table_ids_for_series(
                        db, kept, paths, grant_cache
                    )
                    spot_tables = expand_closure_to_tables(closure, paths)
                    if spot_tables & y_base & k_base:
                        any_overlap = True
                        break
            if any_overlap:
                break
        if not any_overlap:
            await db.execute(
                delete(NightSeriesSpotClosure).where(
                    NightSeriesSpotClosure.id == closure.id
                )
            )


async def apply_resolution_closures(
    db: AsyncSession,
    candidate: NightSeries,
    other_series_id: UUID,
    action: str,
    conflicts: list[dict],
    tz_name: str,
) -> list[str]:
    """Create spot closures and per-occurrence blocks. Returns booking ids for email."""
    conflict = next(
        (c for c in conflicts if c["other_series_id"] == str(other_series_id)),
        None,
    )
    if conflict is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No conflict with that series",
        )
    if action == "close_own":
        yielding_id = candidate.id
        kept_id = other_series_id
    elif action == "close_other":
        yielding_id = other_series_id
        kept_id = candidate.id
    else:
        raise HTTPException(status_code=400, detail="Invalid overlap_resolution action")

    paths = await load_org_table_paths(db, candidate.organization_id)
    block_svc = NightResourceBlockService(db)
    email_ids: list[str] = []

    for spot_data in conflict["shared_spots"]:
        closure = NightSeriesSpotClosure(
            yielding_series_id=yielding_id,
            kept_series_id=kept_id,
            venue_id=UUID(spot_data["venue_id"])
            if spot_data.get("venue_id")
            else None,
            room_id=UUID(spot_data["room_id"]) if spot_data.get("room_id") else None,
            room_table_id=UUID(spot_data["room_table_id"])
            if spot_data.get("room_table_id")
            else None,
        )
        db.add(closure)
        await db.flush()

        yielding = await db.get(NightSeries, yielding_id)
        kept = await db.get(NightSeries, kept_id)
        if yielding is None or kept is None:
            continue
        today = datetime.now(tz=ZoneInfo("UTC")).astimezone(ZoneInfo(tz_name)).date()
        range_end = today + timedelta(days=31 * HORIZON_MONTHS)
        y_win = iter_series_occurrence_windows(yielding, tz_name, today, range_end)
        k_win = iter_series_occurrence_windows(kept, tz_name, today, range_end)
        spot = ResourceSpot(
            venue_id=closure.venue_id,
            room_id=closure.room_id,
            room_table_id=closure.room_table_id,
        )

        for _, ys, ye in y_win:
            for _, ks, ke in k_win:
                if not times_overlap(ys, ye, ks, ke):
                    continue
                occ = await occurrence_for_series_start(db, yielding_id, ys)
                if occ is None:
                    continue
                body = NightResourceBlockCreate(
                    occurrence_id=occ.id,
                    venue_id=closure.venue_id,
                    room_id=closure.room_id,
                    room_table_id=closure.room_table_id,
                )
                try:
                    await block_svc.create_block(
                        body, spot_closure_id=closure.id
                    )
                except HTTPException as exc:
                    if exc.status_code != 409:
                        raise
                email_ids.extend(block_svc.consume_email_booking_ids())

    return email_ids


async def sync_auto_blocks_for_series(
    db: AsyncSession, series_id: UUID, tz_name: str
) -> list[str]:
    """Ensure blocks exist for all future colliding nights from spot closures."""
    series = await db.get(NightSeries, series_id)
    if series is None:
        return []
    closures = await db.execute(
        select(NightSeriesSpotClosure).where(
            (NightSeriesSpotClosure.yielding_series_id == series_id)
            | (NightSeriesSpotClosure.kept_series_id == series_id)
        )
    )
    rows = list(closures.scalars().all())
    email_ids: list[str] = []
    block_svc = NightResourceBlockService(db)
    today = datetime.now(tz=ZoneInfo("UTC")).astimezone(ZoneInfo(tz_name)).date()
    range_end = today + timedelta(days=31 * HORIZON_MONTHS)

    for closure in rows:
        yielding = await db.get(NightSeries, closure.yielding_series_id)
        kept = await db.get(NightSeries, closure.kept_series_id)
        if yielding is None or kept is None:
            continue
        y_win = iter_series_occurrence_windows(yielding, tz_name, today, range_end)
        k_win = iter_series_occurrence_windows(kept, tz_name, today, range_end)
        for _, ys, ye in y_win:
            for _, ks, ke in k_win:
                if not times_overlap(ys, ye, ks, ke):
                    continue
                occ = await occurrence_for_series_start(
                    db, closure.yielding_series_id, ys
                )
                if occ is None:
                    continue
                existing = await db.execute(
                    select(NightResourceBlock).where(
                        NightResourceBlock.occurrence_id == occ.id,
                        NightResourceBlock.spot_closure_id == closure.id,
                    )
                )
                if existing.scalar_one_or_none():
                    continue
                body = NightResourceBlockCreate(
                    occurrence_id=occ.id,
                    venue_id=closure.venue_id,
                    room_id=closure.room_id,
                    room_table_id=closure.room_table_id,
                )
                try:
                    await block_svc.create_block(
                        body, spot_closure_id=closure.id
                    )
                except HTTPException as exc:
                    if exc.status_code != 409:
                        raise
                email_ids.extend(block_svc.consume_email_booking_ids())
    return email_ids


async def list_org_conflicts(
    db: AsyncSession, organization_id: UUID
) -> list[dict]:
    result = await db.execute(
        select(NightSeries).where(
            NightSeries.organization_id == organization_id,
            NightSeries.deleted_at.is_(None),
        )
    )
    all_conflicts: list[dict] = []
    seen_pairs: set[tuple[str, str]] = set()
    for series in result.scalars().all():
        conflicts = await find_conflicts_for_candidate(db, series)
        for c in conflicts:
            pair = (str(series.id), c["other_series_id"])
            rev = (c["other_series_id"], str(series.id))
            if pair in seen_pairs or rev in seen_pairs:
                continue
            seen_pairs.add(pair)
            entry = dict(c)
            entry["series_id"] = str(series.id)
            entry["series_name"] = series.name
            all_conflicts.append(entry)
    return all_conflicts