"""Tests for organisation homepage preview API."""
from datetime import timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.schemas import GameSystemCreate, NightTableCreate
from app.domain.organization.entity import Organization
from app.services.night_service import NightService

from tests.api.v1.test_night import _as_gm


@pytest.mark.asyncio
async def test_list_public_excludes_private_orgs(
    admin_client: AsyncClient, client: AsyncClient
):
    pub = await admin_client.post(
        "/api/v1/organizations/",
        json={"name": "Public Club", "slug": "public-club-list"},
    )
    assert pub.status_code == 201
    pub_id = pub.json()["id"]
    await admin_client.patch(
        f"/api/v1/organizations/{pub_id}/public",
        json={"is_public": True},
    )

    priv = await admin_client.post(
        "/api/v1/organizations/",
        json={"name": "Private Club", "slug": "private-club-list"},
    )
    assert priv.status_code == 201

    response = await client.get("/api/v1/organizations/public")
    assert response.status_code == 200
    slugs = {item["slug"] for item in response.json()}
    assert "public-club-list" in slugs
    assert "private-club-list" not in slugs


@pytest.mark.asyncio
async def test_home_preview_anonymous_lists_public_org_with_table(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    service = NightService(db_session)
    gm_user = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    await service.create_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="D&D",
            title="Preview Table",
            language="en",
            max_players=5,
            publish=True,
        ),
        gm_user,
        now_utc=now_utc,
    )

    response = await client.get("/api/v1/organizations/home-preview")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    row = next(
        r for r in data if r["id"] == night_stack["organization_id"]
    )
    assert row["tables"]
    table = row["tables"][0]
    assert table["title"] == "Preview Table"
    assert "host" not in table
    assert "created_by_user_id" not in table
    assert "confirmed_players" not in table


@pytest.mark.asyncio
async def test_home_preview_private_org_hidden_from_anonymous(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
):
    org = await db_session.get(Organization, UUID(night_stack["organization_id"]))
    org.is_public = False
    await db_session.commit()

    listed = await client.get("/api/v1/organizations/home-preview")
    assert listed.status_code == 200
    ids = {row["id"] for row in listed.json()}
    assert night_stack["organization_id"] not in ids

    by_id = await client.get(
        f"/api/v1/organizations/home-preview"
        f"?organization_id={night_stack['organization_id']}"
    )
    assert by_id.status_code == 404


@pytest.mark.asyncio
async def test_home_preview_member_sees_private_org(
    client: AsyncClient,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    org = await db_session.get(Organization, UUID(night_stack["organization_id"]))
    org.is_public = False
    await db_session.commit()
    await _as_gm(db_session, test_user["id"], night_stack["organization_id"])

    response = await client.get(
        f"/api/v1/organizations/home-preview"
        f"?organization_id={night_stack['organization_id']}",
        headers={"X-User-ID": test_user["id"]},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == night_stack["organization_id"]