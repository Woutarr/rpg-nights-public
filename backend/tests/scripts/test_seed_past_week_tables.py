"""Coverage checks for past-week club night fixtures."""
from uuid import uuid4

from scripts.seed_club_nights import build_past_week_session_tables, past_week_coverage_snapshot


def _fake_ids(count: int) -> list:
    return [uuid4() for _ in range(count)]


def test_leiden_past_weeks_cover_every_player_and_gm():
    gm_ids = _fake_ids(7)
    player_ids = _fake_ids(23)
    system_ids = _fake_ids(4)

    for offset, title_offset in ((-1, 0), (-2, 3)):
        hosted, booked = past_week_coverage_snapshot(
            gm_ids,
            player_ids,
            occurrence_weeks_offset=offset,
            system_ids=system_ids,
            title_index_offset=title_offset,
        )
        assert hosted == set(gm_ids)
        assert booked == set(player_ids)

        tables = build_past_week_session_tables(
            gm_ids,
            player_ids,
            occurrence_weeks_offset=offset,
            system_ids=system_ids,
            title_index_offset=title_offset,
        )
        assert len(tables) == len(gm_ids)
        for table in tables:
            assert table.occurrence_weeks_offset == offset
            assert table.close_credit_awarded
            assert len(table.confirmed_user_ids) <= table.max_players
            assert table.max_players == len(table.confirmed_user_ids)


def test_hague_past_weeks_cover_every_player_and_gm():
    gm_ids = _fake_ids(6)
    player_ids = _fake_ids(15)
    system_ids = _fake_ids(4)

    for offset, title_offset in ((-1, 1), (-2, 4)):
        hosted, booked = past_week_coverage_snapshot(
            gm_ids,
            player_ids,
            occurrence_weeks_offset=offset,
            system_ids=system_ids,
            title_index_offset=title_offset,
        )
        assert hosted == set(gm_ids)
        assert booked == set(player_ids)