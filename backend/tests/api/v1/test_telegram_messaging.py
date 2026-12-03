"""API tests for Telegram messaging integration."""
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import AuditLog
from app.domain.messaging.entity import OrgMessageSchedule

TOKEN = "123456789:ABCDEFghijklmnop"
CHAT_ID = "-1001234567890"


async def _save_token(
    client: AsyncClient,
    org_id: str,
    monkeypatch: pytest.MonkeyPatch,
    *,
    enabled: bool = False,
) -> None:
    class _OkClient:
        async def get_me(self, token: str) -> dict:
            assert token == TOKEN
            return {"id": 123, "username": "testbot"}

        async def get_chat(self, token: str, chat_id: str) -> dict:
            return {"id": int(chat_id), "type": "supergroup"}

        async def send_message(self, token: str, chat_id: str, text: str) -> None:
            pass

    monkeypatch.setattr(
        "app.services.messaging.telegram_integration_service.TelegramBotClient",
        lambda: _OkClient(),
    )
    monkeypatch.setattr(
        "app.services.messaging.telegram_chat_service.TelegramBotClient",
        lambda: _OkClient(),
    )

    response = await client.put(
        f"/api/v1/organizations/{org_id}/messaging/integrations/telegram",
        json={"bot_token": TOKEN},
    )
    assert response.status_code == 200
    body = response.json()
    assert TOKEN not in str(body)
    assert body["has_bot_token"] is True
    assert body.get("masked_bot_token")


async def _add_chat(
    client: AsyncClient,
    org_id: str,
    monkeypatch: pytest.MonkeyPatch,
    *,
    label: str = "Announcements",
) -> str:
    await _save_token(client, org_id, monkeypatch)
    response = await client.post(
        f"/api/v1/organizations/{org_id}/messaging/telegram/chats",
        json={"label": label, "chat_id": CHAT_ID},
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.mark.asyncio
async def test_telegram_invalid_token(
    org_admin_client: AsyncClient,
    test_organization: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    class _BadClient:
        async def get_me(self, token: str) -> dict:
            from app.infrastructure.telegram_client import TelegramBotError

            raise TelegramBotError("Unauthorized")

    monkeypatch.setattr(
        "app.services.messaging.telegram_integration_service.TelegramBotClient",
        lambda: _BadClient(),
    )
    response = await org_admin_client.put(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/telegram",
        json={"bot_token": TOKEN},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_telegram_enable_without_setup(
    org_admin_client: AsyncClient,
    test_organization: dict,
):
    response = await org_admin_client.put(
        f"/api/v1/organizations/{test_organization['id']}/messaging/integrations/telegram",
        json={"enabled": True},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_telegram_add_chat_and_schedule(
    org_admin_client: AsyncClient,
    test_organization: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    org_id = test_organization["id"]
    chat_row_id = await _add_chat(org_admin_client, org_id, monkeypatch)
    response = await org_admin_client.patch(
        f"/api/v1/organizations/{org_id}/messaging/messages/OPEN_SEAT_DIGEST",
        json={
            "channels": ["TELEGRAM"],
            "telegram_chat_id": chat_row_id,
        },
    )
    assert response.status_code == 200
    assert response.json()["telegram_chat_id"] == chat_row_id


@pytest.mark.asyncio
async def test_telegram_delete_chat_clears_schedule(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    org_id = test_organization["id"]
    chat_row_id = await _add_chat(org_admin_client, org_id, monkeypatch)
    await org_admin_client.patch(
        f"/api/v1/organizations/{org_id}/messaging/messages/OPEN_SEAT_DIGEST",
        json={
            "channels": ["TELEGRAM"],
            "telegram_chat_id": chat_row_id,
        },
    )
    response = await org_admin_client.delete(
        f"/api/v1/organizations/{org_id}/messaging/telegram/chats/{chat_row_id}"
    )
    assert response.status_code == 204

    from uuid import UUID

    schedule = (
        await db_session.execute(
            select(OrgMessageSchedule).where(
                OrgMessageSchedule.organization_id == UUID(org_id),
                OrgMessageSchedule.message_type == "OPEN_SEAT_DIGEST",
            )
        )
    ).scalar_one()
    assert schedule.telegram_chat_id is None


@pytest.mark.asyncio
async def test_telegram_audit_on_chat_create(
    org_admin_client: AsyncClient,
    test_organization: dict,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    org_id = test_organization["id"]
    await _add_chat(org_admin_client, org_id, monkeypatch)
    result = await db_session.execute(
        select(AuditLog).where(AuditLog.entity_type == "org_telegram_chat")
    )
    rows = result.scalars().all()
    assert len(rows) >= 1
    assert TOKEN not in str(rows[-1].new_data)