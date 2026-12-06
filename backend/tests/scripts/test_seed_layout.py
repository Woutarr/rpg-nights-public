"""Venue layout, session-to-slot assignment, and credit fixture helpers."""
from datetime import date
from uuid import uuid4

import pytest

from app.domain.gm_credit.entity import GmCreditRedemptionStatus
from app.domain.shared.entity import NightTableStatus

from scripts.seed_club_nights import (
    ADULT_SERIES_MIN_AGE,
    HAGUE_VENUE_SPECS,
    LEIDEN_VENUE_SPECS,
    PRIVATE_VENUE_SPECS,
    MAX_TABLES_PER_ROOM,
    TableFixture,
    _next_weekday,
    adult_series_closure_plan,
    assign_specs_to_table_slots,
    build_credit_seed_plan,
    build_hague_adult_series_specs,
    build_hague_upcoming_specs,
    build_private_adult_series_specs,
    build_private_upcoming_specs,
    build_leiden_adult_series_specs,
    build_leiden_upcoming_specs,
    build_past_week_session_tables,
    past_credit_ledger_plan,
    session_event_plan_summary,
    slots_per_venue,
    total_physical_table_slots,
    validate_adult_series_closure_plan,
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
    [LEIDEN_VENUE_SPECS, HAGUE_VENUE_SPECS, PRIVATE_VENUE_SPECS],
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

    private_gm_ids = _fake_ids(6)
    private_player_ids = _fake_ids(14)
    private = build_private_upcoming_specs(
        private_gm_ids, private_player_ids, systems
    )
    assert len(private) <= total_physical_table_slots(PRIVATE_VENUE_SPECS)
    assert all(spec.occurrence_weeks_offset == 0 for spec in private)
    assign_specs_to_table_slots(private, PRIVATE_VENUE_SPECS)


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


def _full_org_session_specs(gm_count: int, player_count: int) -> tuple[list, list[TableFixture]]:
    gm_ids = _fake_ids(gm_count)
    player_ids = _fake_ids(player_count)
    past_player_ids = _fake_ids(player_count + 2)
    system_ids = _fake_ids(4)
    specs: list[TableFixture] = []
    systems = {
        "dungeons and dragons 5e": system_ids[0],
        "pathfinder 2e": system_ids[1],
        "call of cthulhu": system_ids[2],
        "blades in the dark": system_ids[3],
    }
    if gm_count >= 7:
        specs.extend(build_leiden_upcoming_specs(gm_ids, player_ids, systems))
    else:
        specs.extend(build_hague_upcoming_specs(gm_ids, player_ids, systems))
    for offset in (-1, -2):
        title_offset = 0 if gm_count >= 7 else 1
        specs.extend(
            build_past_week_session_tables(
                gm_ids,
                past_player_ids,
                occurrence_weeks_offset=offset,
                system_ids=system_ids,
                title_index_offset=title_offset if offset == -1 else title_offset + 3,
            )
        )
    return gm_ids, specs


@pytest.mark.parametrize("gm_count,player_count", [(7, 21), (6, 14)])
def test_credit_seed_plan_non_negative_and_redemption_statuses(
    gm_count: int, player_count: int
):
    gm_ids, specs = _full_org_session_specs(gm_count, player_count)
    plan = build_credit_seed_plan(gm_ids, specs)
    assert len(plan.migration_user_ids) == 3
    assert plan.migration_amount == 10
    statuses = {item.status for item in plan.redemptions}
    assert statuses == {
        GmCreditRedemptionStatus.COMPLETED.value,
        GmCreditRedemptionStatus.ACCEPTED.value,
        GmCreditRedemptionStatus.REQUESTED.value,
        GmCreditRedemptionStatus.REJECTED.value,
        GmCreditRedemptionStatus.CANCELLED.value,
    }
    pending_users = [
        item.user_id
        for item in plan.redemptions
        if item.status == GmCreditRedemptionStatus.REQUESTED.value
    ]
    assert len(pending_users) == len(set(pending_users))


def test_session_event_plan_summary_matches_fixture_bookings():
    _, leiden_specs = _full_org_session_specs(7, 21)
    summary = session_event_plan_summary(leiden_specs)
    cancelled_today = sum(len(s.cancelled_today_user_ids) for s in leiden_specs)
    confirmed_seats = sum(len(s.confirmed_user_ids) for s in leiden_specs)
    assert summary.booking_confirmed == confirmed_seats + cancelled_today
    assert summary.booking_cancelled == cancelled_today
    assert summary.booking_waitlisted == sum(
        len(s.waiting_user_ids) for s in leiden_specs
    )
    assert summary.booking_no_show == 1
    assert summary.table_status_changes == sum(
        1 for s in leiden_specs if s.status != NightTableStatus.DRAFT.value
    )
    required_actions = {
        "booking_confirmed",
        "booking_cancelled",
        "booking_waitlisted",
        "booking_no_show",
        "table_status_changes",
    }
    assert required_actions.issubset(
        {k for k, v in summary.__dict__.items() if v > 0}
    )


@pytest.mark.parametrize(
    "venues,build_adult",
    [
        (LEIDEN_VENUE_SPECS, build_leiden_adult_series_specs),
        (HAGUE_VENUE_SPECS, build_hague_adult_series_specs),
        (PRIVATE_VENUE_SPECS, build_private_adult_series_specs),
    ],
)
def test_adult_series_specs_and_closure_plan(venues, build_adult):
    if venues is LEIDEN_VENUE_SPECS:
        gm_count, player_count = 7, 21
    else:
        gm_count, player_count = 6, 14
    gm_ids = _fake_ids(gm_count)
    player_ids = _fake_ids(player_count)
    systems = {
        "dungeons and dragons 5e": uuid4(),
        "pathfinder 2e": uuid4(),
        "call of cthulhu": uuid4(),
        "blades in the dark": uuid4(),
    }
    specs = build_adult(gm_ids, player_ids, systems)
    assert len(specs) == 2
    assert all(spec.min_age is not None and spec.min_age >= ADULT_SERIES_MIN_AGE for spec in specs)
    plan = validate_adult_series_closure_plan(venues, specs)
    assert len(plan.planted_table_slots) == 2
    planted = set(plan.planted_table_slots)
    assert plan.blocked_room_table_slot not in planted
    assert plan.blocked_room_first_table_slot not in planted
    assert plan.blocked_venue_first_table_slot not in planted
    closure = adult_series_closure_plan()
    assert closure.blocked_room_table_slot == plan.blocked_room_table_slot
    room_span = set(
        range(
            plan.blocked_room_first_table_slot,
            plan.blocked_room_first_table_slot + MAX_TABLES_PER_ROOM,
        )
    )
    assert planted.isdisjoint(room_span)
    per_venue = slots_per_venue(venues)
    venue_b = set(
        range(
            plan.blocked_venue_first_table_slot,
            plan.blocked_venue_first_table_slot + per_venue[1],
        )
    )
    assert planted.isdisjoint(venue_b)