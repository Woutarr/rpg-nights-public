"""Telegram dispatcher sends via bot token and chat id."""
from uuid import uuid4

from app.core.crypto import encrypt_secret
from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import MessageChannel
from app.services.messaging.dispatch_target import DispatchTarget
from app.services.messaging.telegram.dispatcher import TelegramDispatcher

TOKEN = "123456789:ABCDEFghijklmnop"


class _FakeClient:
    def __init__(self) -> None:
        self.last_token: str | None = None
        self.last_chat_id: str | None = None
        self.last_text: str | None = None

    async def send_message(self, token: str, chat_id: str, text: str) -> None:
        self.last_token = token
        self.last_chat_id = chat_id
        self.last_text = text


async def test_send_part_uses_integration_token_and_target_chat():
    client = _FakeClient()
    dispatcher = TelegramDispatcher(client=client)
    integration = OrgChannelIntegration(
        organization_id=uuid4(),
        channel=MessageChannel.TELEGRAM.value,
        enabled=True,
        secret_encrypted=encrypt_secret(TOKEN),
    )
    target = DispatchTarget(telegram_chat_id="-100123")
    assert dispatcher.can_send(integration, target=target)
    await dispatcher.send_part(integration, "hello", target=target)
    assert client.last_token == TOKEN
    assert client.last_chat_id == "-100123"
    assert client.last_text == "hello"


async def test_can_send_false_without_token_or_chat():
    dispatcher = TelegramDispatcher()
    integration = OrgChannelIntegration(
        organization_id=uuid4(),
        channel=MessageChannel.TELEGRAM.value,
        enabled=True,
    )
    assert dispatcher.can_send(integration, target=None) is False
    integration.secret_encrypted = encrypt_secret(TOKEN)
    assert dispatcher.can_send(integration, target=None) is False