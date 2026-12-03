"""Venue layout, session-to-slot assignment, and credit fixture helpers."""
from datetime import date
from uuid import uuid4

import pytest

from scripts.seed_club_nights import (
    HAGUE_VENUE_SPECS,
    LEIDEN_VENUE_SPECS,
    MAX_TABLES_PER_ROOM,
    TableFixture,
    _next_weekday,
    assign_specs_to_table_slots,
    build_hague_upcoming_specs,
    build_leiden_upcoming_specs,
    build_past_week_session_tables,
    past_credit_ledger_plan,
    slots_per_venue,
    total_physical_table_slots,
    validate_venue_specs,
)


def _fake_ids(count: int) -> list:
    return [uuid4() for _ in range(count)]


def _leiden_like_session_specs() -> list[TableFixture]:
    gm_ids = _fake_ids(7)
    player_ids = _fake_ids(21)
    past_player_ids = _fake_ids(23)
    system_ids = _fake_ids(4)
    upcoming = [
        TableFixture(
            title=f"Upcoming {i}",
            description="",
            gm_user_id=gm_ids[i % len(gm_ids)],
            game_system_id=system_ids[0],
            max_players=4,
        )
        for i in range(9)
    ]
    past_week_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-1,
        system_ids=system_ids,
        title_index_offset=0,
    )
    two_weeks_ago_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-2,
        system_ids=system_ids,
        title_index_offset=3,
    )
    return [*upcoming, *past_week_tables, *two_weeks_ago_tables]


@pytest.mark.parametrize(
    "venues",
    [LEIDEN_VENUE_SPECS, HAGUE_VENUE_SPECS],
)
def test_org_venue_layout_has_two_venues_and_room_table_cap(venues):
    validate_venue_specs(venues)
    assert len(venues) >= 2
    for venue in venues:
        assert len(venue.rooms) >= 2
        for room in venue.rooms:
            assert 1 <= room.table_count <= MAX_TABLES_PER_ROOM
    assert total_physical_table_slots(venues) == 12
    assert len(slots_per_venue(venues)) == 2
    assert slots_per_venue(venues) == [6, 6]


def test_assign_specs_unique_slots_per_occurrence():
    specs = _leiden_like_session_specs()
    assignments = assign_specs_to_table_slots(specs, LEIDEN_VENUE_SPECS)
    assert len(assignments) == len(specs)

    by_offset: dict[int, list[int]] = {}
    for slot_index, spec in assignments:
        by_offset.setdefault(spec.occurrence_weeks_offset, []).append(slot_index)

    for offset, slots in by_offset.items():
        assert len(slots) == len(set(slots))
        expected = sum(1 for s in specs if s.occurrence_weeks_offset == offset)
        assert len(slots) == expected


def test_assign_specs_uses_both_venues_for_upcoming_week():
    specs = _leiden_like_session_specs()
    assignments = assign_specs_to_table_slots(specs, LEIDEN_VENUE_SPECS)
    upcoming_slots = {
        slot
        for slot, spec in assignments
        if spec.occurrence_weeks_offset == 0
    }
    venue_a = set(range(0, 6))
    venue_b = set(range(6, 12))
    assert upcoming_slots & venue_a
    assert upcoming_slots & venue_b


def test_assign_specs_rejects_too_many_sessions_for_one_occurrence():
    specs = [
        TableFixture(
            title=f"T{i}",
            description="",
            gm_user_id=uuid4(),
            game_system_id=uuid4(),
            max_players=4,
        )
        for i in range(13)
    ]
    with pytest.raises(ValueError, match="physical slots"):
        assign_specs_to_table_slots(specs, LEIDEN_VENUE_SPECS)


def test_upcoming_builders_use_offset_zero_and_fit_physical_slots():
    gm_ids = _fake_ids(7)
    player_ids = _fake_ids(21)
    systems = {
        "dungeons and dragons 5e": uuid4(),
        "pathfinder 2e": uuid4(),
        "call of cthulhu": uuid4(),
        "blades in the dark": uuid4(),
    }
    leiden = build_leiden_upcoming_specs(gm_ids, player_ids, systems)
    assert len(leiden) <= total_physical_table_slots(LEIDEN_VENUE_SPECS)
    assert all(spec.occurrence_weeks_offset == 0 for spec in leiden)
    assign_specs_to_table_slots(leiden, LEIDEN_VENUE_SPECS)

    hague_gm_ids = _fake_ids(6)
    hague_player_ids = _fake_ids(14)
    hague = build_hague_upcoming_specs(hague_gm_ids, hague_player_ids, systems)
    assert len(hague) <= total_physical_table_slots(HAGUE_VENUE_SPECS)
    assert all(spec.occurrence_weeks_offset == 0 for spec in hague)
    assign_specs_to_table_slots(hague, HAGUE_VENUE_SPECS)


def test_next_weekday_skips_today_when_it_is_series_day():
    thursday = date(2026, 12, 3)  # weekday 3
    assert _next_weekday(thursday, 3) == date(2026, 12, 10)
    wednesday = date(2026, 12, 2)
    assert _next_weekday(wednesday, 2) == date(2026, 12, 9)
    friday = date(2026, 12, 4)
    assert _next_weekday(friday, 2) == date(2026, 12, 9)


def test_past_credit_ledger_plan_one_row_per_awarded_session():
    gm_ids = _fake_ids(7)
    player_ids = _fake_ids(23)
    system_ids = _fake_ids(4)
    specs: list[TableFixture] = []
    for offset in (-1, -2):
        specs.extend(
            build_past_week_session_tables(
                gm_ids,
                player_ids,
                occurrence_weeks_offset=offset,
                system_ids=system_ids,
                title_index_offset=0,
            )
        )
    plan = past_credit_ledger_plan(specs, gm_credit_per_session=1)
    credited = [s for s in specs if s.close_credit_awarded]
    assert len(plan) == len(credited)
    for gm_id, amount in plan:
        assert amount == 1
        assert gm_id in gm_ids
    assert sum(amount for _, amount in plan) == len(gm_ids) * 2