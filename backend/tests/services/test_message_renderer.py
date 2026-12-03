"""Renderer tests for non-open-seat message types."""
from datetime import date
from uuid import uuid4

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