"""Game system catalog image upload and delivery."""
import base64

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.domain.night.entity import GameSystem

MINI_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture
def media_root(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", str(tmp_path))
    return tmp_path


@pytest.fixture
async def any_game_system(db_session):
    from uuid import uuid4

    gs = GameSystem(id=uuid4(), name="Fixture System", normalized_name="fixture system")
    db_session.add(gs)
    await db_session.commit()
    await db_session.refresh(gs)
    return gs


class TestGameSystemImage:
    async def test_upload_list_and_serve(
        self,
        admin_client: AsyncClient,
        any_game_system: GameSystem,
        media_root,
    ):
        system_id = str(any_game_system.id)
        response = await admin_client.post(
            f"/api/v1/nights/game-systems/{system_id}/image",
            files={"file": ("cover.png", MINI_PNG, "image/png")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["image_url"]
        assert "/api/v1/media/" in data["image_url"]

        listed = await admin_client.get("/api/v1/nights/game-systems/all")
        assert listed.status_code == 200
        row = next(item for item in listed.json() if item["id"] == system_id)
        assert row["image_url"] == data["image_url"]

        media_path = data["image_url"].split("/api/v1/media/")[1].split("/content")[0]
        content = await admin_client.get(f"/api/v1/media/{media_path}/content")
        assert content.status_code == 200
        assert content.headers["content-type"] == "image/png"
        assert content.content.startswith(b"\x89PNG")

    async def test_delete_image(
        self,
        admin_client: AsyncClient,
        any_game_system: GameSystem,
        media_root,
    ):
        system_id = str(any_game_system.id)
        await admin_client.post(
            f"/api/v1/nights/game-systems/{system_id}/image",
            files={"file": ("cover.png", MINI_PNG, "image/png")},
        )
        response = await admin_client.delete(
            f"/api/v1/nights/game-systems/{system_id}/image"
        )
        assert response.status_code == 200
        assert response.json()["image_url"] is None

    async def test_set_external_image_url(
        self,
        admin_client: AsyncClient,
        any_game_system: GameSystem,
    ):
        system_id = str(any_game_system.id)
        response = await admin_client.patch(
            f"/api/v1/nights/game-systems/{system_id}/image-url",
            json={"image_url": "/game-systems/pathfinder-2e.png"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["image_url"] == "/game-systems/pathfinder-2e.png"
        assert data["image_external_url"] == "/game-systems/pathfinder-2e.png"

    async def test_upload_clears_external_url(
        self,
        admin_client: AsyncClient,
        any_game_system: GameSystem,
        media_root,
    ):
        system_id = str(any_game_system.id)
        await admin_client.patch(
            f"/api/v1/nights/game-systems/{system_id}/image-url",
            json={"image_url": "https://example.com/tile.png"},
        )
        response = await admin_client.post(
            f"/api/v1/nights/game-systems/{system_id}/image",
            files={"file": ("cover.png", MINI_PNG, "image/png")},
        )
        assert response.status_code == 200
        assert response.json()["image_external_url"] is None
        assert "/api/v1/media/" in (response.json()["image_url"] or "")


class TestGameSystemImageOrgAdminDenied:
    async def test_list_all_forbidden_for_org_admin(
        self,
        org_admin_client: AsyncClient,
    ):
        response = await org_admin_client.get("/api/v1/nights/game-systems/all")
        assert response.status_code == 403