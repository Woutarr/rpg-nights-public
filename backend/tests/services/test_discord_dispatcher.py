"""Discord dispatcher uses per-run webhook secret."""
from app.core.crypto import encrypt_secret
from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import MessageChannel
from app.services.messaging.discord.dispatcher import DiscordDispatcher
from app.services.messaging.dispatch_target import DispatchTarget

WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnop"


class _FakeClient:
    def __init__(self) -> None:
        self.last_url: str | None = None

    async def send_content(self, webhook_url: str, content: str) -> None:
        self.last_url = webhook_url
        assert content == "hello"


async def test_send_part_uses_dispatch_target_secret():
    client = _FakeClient()
    dispatcher = DiscordDispatcher(client=client)
    integration = OrgChannelIntegration(
        organization_id=__import__("uuid").uuid4(),
        channel=MessageChannel.DISCORD.value,
        enabled=True,
    )
    target = DispatchTarget(discord_secret_encrypted=encrypt_secret(WEBHOOK))
    assert dispatcher.can_send(integration, target=target)
    await dispatcher.send_part(integration, "hello", target=target)
    assert client.last_url == WEBHOOK

def test_render_non_empty_digest_returns_parts():
    """Regression: render must call render_org_message with a single digest."""
    from datetime import date
    from uuid import uuid4

    from app.services.messaging.digest_types import (
        DigestTableRow,
        DigestVenueGroup,
        OpenSeatDigest,
    )

    venue_id = uuid4()
    digest = OpenSeatDigest(
        organization_id=uuid4(),
        org_slug="test-org",
        target_date=date(2026, 1, 15),
        venue_groups=[
            DigestVenueGroup(
                venue_id=venue_id,
                venue_name="Main Hall",
                tables=[
                    DigestTableRow(
                        table_id=uuid4(),
                        title="Table 0",
                        confirmed_count=2,
                        max_players=5,
                        venue_id=venue_id,
                        venue_name="Main Hall",
                        room_name="Room A",
                        table_label="T1",
                    )
                ],
            )
        ],
    )
    parts = DiscordDispatcher(client=_FakeClient()).render(digest, ["en"])
    assert parts
    assert "Table 0" in parts[0]
