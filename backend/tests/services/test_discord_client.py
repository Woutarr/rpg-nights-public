"""Discord webhook client tests."""
import httpx
import pytest

from app.infrastructure.discord_client import DiscordWebhookClient, DiscordWebhookError


class _StatusTransport(httpx.AsyncBaseTransport):
    def __init__(self, status: int, body: str = "") -> None:
        self.status = status
        self.body = body

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(self.status, text=self.body, request=request)


@pytest.mark.asyncio
async def test_send_content_success():
    client = DiscordWebhookClient(transport=_StatusTransport(204))
    await client.send_content(
        "https://discord.com/api/webhooks/1/token", "hello"
    )


@pytest.mark.asyncio
async def test_send_content_404():
    client = DiscordWebhookClient(transport=_StatusTransport(404))
    with pytest.raises(DiscordWebhookError, match="not found"):
        await client.send_content(
            "https://discord.com/api/webhooks/1/token", "hello"
        )