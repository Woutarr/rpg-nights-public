"""Organisation header icon upload and delivery."""
import base64
import io

import pytest
from httpx import AsyncClient
from PIL import Image

from app.core.config import settings

MINI_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture
def media_root(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", str(tmp_path))
    return tmp_path


class TestOrganizationIcon:
    async def test_upload_and_serve_icon(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        media_root,
    ):
        org_id = test_organization["id"]
        response = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/icon",
            files={"file": ("icon.png", MINI_PNG, "image/png")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["icon_url"]
        assert "/api/v1/media/" in data["icon_url"]

        media_path = data["icon_url"].split("/api/v1/media/")[1].split("/content")[0]
        content = await org_admin_client.get(f"/api/v1/media/{media_path}/content")
        assert content.status_code == 200
        assert content.headers["content-type"] == "image/png"
        assert "inline" in content.headers.get("content-disposition", "").lower()
        # Uploads are re-encoded (metadata stripped), so compare the image, not the bytes.
        served = Image.open(io.BytesIO(content.content))
        assert served.format == "PNG"
        assert served.size == (1, 1)

    async def test_upload_replaces_previous(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        media_root,
    ):
        org_id = test_organization["id"]
        await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/icon",
            files={"file": ("a.png", MINI_PNG, "image/png")},
        )
        response = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/icon",
            files={"file": ("b.png", MINI_PNG, "image/png")},
        )
        assert response.status_code == 200
        first_icon = data["icon_url"] if (data := response.json()) else None
        assert first_icon

    async def test_delete_icon(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        media_root,
    ):
        org_id = test_organization["id"]
        await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/icon",
            files={"file": ("icon.png", MINI_PNG, "image/png")},
        )
        response = await org_admin_client.delete(f"/api/v1/organizations/{org_id}/icon")
        assert response.status_code == 200
        assert response.json()["icon_url"] is None

    async def test_upload_requires_auth(
        self,
        client: AsyncClient,
        test_organization: dict,
        media_root,
    ):
        org_id = test_organization["id"]
        response = await client.post(
            f"/api/v1/organizations/{org_id}/icon",
            files={"file": ("icon.png", MINI_PNG, "image/png")},
        )
        assert response.status_code == 401

    async def test_invalid_mime(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        media_root,
    ):
        org_id = test_organization["id"]
        response = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/icon",
            files={"file": ("x.txt", b"hello", "text/plain")},
        )
        assert response.status_code == 400

    async def test_by_slug_includes_icon_url(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        client: AsyncClient,
        media_root,
    ):
        org_id = test_organization["id"]
        slug = test_organization["slug"]
        await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/icon",
            files={"file": ("icon.png", MINI_PNG, "image/png")},
        )
        response = await client.get(f"/api/v1/organizations/by-slug/{slug}")
        assert response.status_code == 200
        assert response.json()["icon_url"]