"""Unit tests for open-seat digest rendering."""
from datetime import date
from uuid import uuid4

from app.services.messaging.digest_renderer import (
    DEFAULT_CHAR_LIMIT,
    render_open_seat_digest,
)
from app.services.messaging.digest_types import DigestTableRow, DigestVenueGroup, OpenSeatDigest


def _sample_digest(table_count: int = 1) -> OpenSeatDigest:
    org_id = uuid4()
    venue_id = uuid4()
    tables = [
        DigestTableRow(
            table_id=uuid4(),
            title=f"Table {index}",
            confirmed_count=2,
            max_players=5,
            venue_id=venue_id,
            venue_name="Main Hall",
            room_name="Room A",
            table_label="T1",
        )
        for index in range(table_count)
    ]
    return OpenSeatDigest(
        organization_id=org_id,
        org_slug="test-org",
        target_date=date(2026, 1, 15),
        venue_groups=[
            DigestVenueGroup(venue_id=venue_id, venue_name="Main Hall", tables=tables)
        ],
    )


def test_render_empty_returns_no_parts():
    digest = _sample_digest()
    digest.venue_groups[0].tables = []
    assert render_open_seat_digest(digest, languages=["en"]) == []


def test_render_single_language_whatsapp_style():
    digest = _sample_digest()
    parts = render_open_seat_digest(digest, languages=["en"])
    assert len(parts) == 1
    assert "The following table opened up today:" in parts[0]
    assert "*Table 0*" in parts[0]
    assert "3/5 available" in parts[0]
    assert "/en/test-org/nights/tables/" in parts[0]


def test_render_bilingual_combined():
    digest = _sample_digest()
    parts = render_open_seat_digest(digest, languages=["en", "nl"])
    assert len(parts) == 1
    assert "The following table opened up today:" in parts[0]
    assert "De volgende tafel is vandaag vrijgekomen:" in parts[0]
    assert "\n\n---\n\n" in parts[0]


def test_render_test_prefix():
    digest = _sample_digest()
    parts = render_open_seat_digest(digest, languages=["en"], test_prefix=True)
    assert parts[0].startswith("[Test] ")


def test_render_discord_escapes_brackets_in_title():
    digest = _sample_digest()
    digest.venue_groups[0].tables[0].title = "D&D [One Shot]"
    parts = render_open_seat_digest(digest, languages=["en"], style="discord")
    assert "[D&D \\[One Shot\\]](" in parts[0] or "\\[One Shot\\]" in parts[0]


def test_render_telegram_escapes_html_in_title():
    digest = _sample_digest()
    digest.venue_groups[0].tables[0].title = "Tom & <Jerry>"
    parts = render_open_seat_digest(digest, languages=["en"], style="telegram")
    assert "Tom &amp; &lt;Jerry&gt;" in parts[0]
    assert '<a href="' in parts[0]


def test_render_discord_uses_link_markdown():
    digest = _sample_digest()
    parts = render_open_seat_digest(
        digest,
        languages=["en"],
        style="discord",
        char_limit=2000,
    )
    assert "](" in parts[0]
    assert "*Table 0*" not in parts[0]


def test_render_plural_header_for_multiple_tables():
    digest = _sample_digest(table_count=2)
    parts = render_open_seat_digest(digest, languages=["en"])
    assert "The following tables opened up today:" in parts[0]


def test_render_splits_when_over_limit():
    digest = _sample_digest(table_count=40)
    parts = render_open_seat_digest(
        digest,
        languages=["en"],
        char_limit=200,
        max_parts=10,
    )
    assert 1 < len(parts) <= 10
    assert any("more tables" in part for part in parts)