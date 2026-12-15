"""Renderer tests for org message types."""
from datetime import date
from uuid import uuid4

import pytest

from app.domain.messaging.enums import MessageType
from app.services.messaging.digest_types import (
    CancellationLine,
    DigestTableRow,
    DigestVenueGroup,
    OrgMessageDigest,
)
from app.services.messaging.message_renderer import render_org_message


def test_cancellation_render_en():
    digest = OrgMessageDigest(
        organization_id=uuid4(),
        org_slug="club",
        message_type=MessageType.CANCELLATIONS,
        cancellations=[
            CancellationLine(
                kind="table",
                local_date=date(2025, 6, 15),
                title="D&D One Shot",
            )
        ],
    )
    parts = render_org_message(digest, languages=["en"], style="whatsapp")
    assert parts
    assert "Cancelled" in parts[0]
    assert "D&D One Shot" in parts[0]

@pytest.mark.parametrize("style", ["whatsapp", "discord", "telegram"])
def test_open_seat_digest_renders_pluralised_header(style):
    from tests.services.test_digest_renderer import _sample_digest

    one = render_org_message(_sample_digest(1), languages=["en"], style=style)
    assert one and "The following table opened up today:" in one[0]

    two = render_org_message(_sample_digest(2), languages=["nl"], style=style)
    assert two and "De volgende tafels zijn vandaag vrijgekomen:" in two[0]
