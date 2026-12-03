"""
Tests for Admin API endpoints.
"""
import pytest
from httpx import AsyncClient


class TestListUsers:
    """Tests for GET /api/v1/admin/users"""

    async def test_list_users_as_admin(
        self, admin_client: AsyncClient, test_organizer: dict, test_user: dict
    ):
        """Super admin can list all users."""
        response = await admin_client.get("/api/v1/admin/users")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 3
        assert len(data["items"]) >= 3

    async def test_list_users_filter_by_role(
        self, admin_client: AsyncClient, test_user: dict
    ):
        """Can filter users by role (#99)."""
        response = await admin_client.get(
            "/api/v1/admin/users", params={"role": "USER"}
        )

        assert response.status_code == 200
        data = response.json()
        assert all(u["global_role"] == "USER" for u in data["items"])

    async def test_list_users_forbidden_for_non_admin(
        self, auth_client: AsyncClient
    ):
        """Non-admin users cannot access admin endpoints (#99)."""
        response = await auth_client.get("/api/v1/admin/users")

        assert response.status_code == 403
        assert "admin" in response.json()["detail"].lower()

    async def test_list_users_unauthorized(self, client: AsyncClient):
        """Unauthenticated request returns 401."""
        response = await client.get("/api/v1/admin/users")

        assert response.status_code == 401

    async def test_list_users_search_query(
        self, admin_client: AsyncClient, test_user: dict
    ):
        response = await admin_client.get(
            "/api/v1/admin/users",
            params={"q": test_user["email"].split("@")[0].upper()},
        )
        assert response.status_code == 200
        data = response.json()
        emails = [u["email"] for u in data["items"]]
        assert test_user["email"] in emails
        assert "organizations" in data["items"][0]

    async def test_list_users_csv_export(self, admin_client: AsyncClient):
        response = await admin_client.get(
            "/api/v1/admin/users",
            params={"format": "csv", "limit": 10},
        )
        assert response.status_code == 200
        assert "text/csv" in response.headers.get("content-type", "")
        body = response.content.decode("utf-8-sig")
        assert body.startswith("name,email,global_role")
        assert "@" in body

    async def test_list_users_filter_by_organization(
        self,
        admin_client: AsyncClient,
        second_test_user: dict,
        test_organization: dict,
    ):
        await admin_client.put(
            f"/api/v1/admin/users/{second_test_user['id']}/organization-memberships",
            json={
                "memberships": [
                    {"organization_id": test_organization["id"], "role": "MEMBER"}
                ]
            },
        )
        response = await admin_client.get(
            "/api/v1/admin/users",
            params={"organization_id": test_organization["id"]},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        ids = {u["id"] for u in data["items"]}
        assert second_test_user["id"] in ids


class TestAdminUserInvite:
    async def test_create_invite_user(self, admin_client: AsyncClient):
        response = await admin_client.post(
            "/api/v1/admin/users",
            json={
                "email": "invite.new@example.com",
                "full_name": "Invited Player",
                "locale": "en",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "invite.new@example.com"
        assert data["email_verified"] is False
        assert data.get("invited_at")

    async def test_create_invite_conflict(self, admin_client: AsyncClient, test_user: dict):
        response = await admin_client.post(
            "/api/v1/admin/users",
            json={"email": test_user["email"], "full_name": "Dup"},
        )
        assert response.status_code == 409


class TestPlatformStats:
    async def test_platform_stats_as_admin(self, admin_client: AsyncClient):
        response = await admin_client.get("/api/v1/admin/stats")
        assert response.status_code == 200
        data = response.json()
        assert "users" in data
        assert "total" in data["users"]


class TestOrganizationStats:
    async def test_org_stats_as_super_admin(
        self, admin_client: AsyncClient, test_organization: dict
    ):
        org_id = test_organization["id"]
        response = await admin_client.get(f"/api/v1/admin/organizations/{org_id}/stats")
        assert response.status_code == 200
        data = response.json()
        assert "member_count" in data
        assert "upcoming_nights" in data
        assert "open_seats" in data


class TestGetUser:
    """Tests for GET /api/v1/admin/users/{id}"""

    async def test_get_user_success(
        self, admin_client: AsyncClient, test_user: dict
    ):
        """Super admin can get user details."""
        response = await admin_client.get(f"/api/v1/admin/users/{test_user['id']}")

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user["email"]

    async def test_get_user_not_found(self, admin_client: AsyncClient):
        """Returns 404 for non-existent user."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await admin_client.get(f"/api/v1/admin/users/{fake_id}")

        assert response.status_code == 404


class TestUpdateUserRole:
    """Tests for PATCH /api/v1/admin/users/{id}/role"""

    async def test_promote_to_super_admin(
        self, admin_client: AsyncClient, test_user: dict
    ):
        """Super admin can promote a user to SUPER_ADMIN."""
        response = await admin_client.patch(
            f"/api/v1/admin/users/{test_user['id']}/role",
            json={"global_role": "SUPER_ADMIN"},
        )

        assert response.status_code == 200
        assert response.json()["global_role"] == "SUPER_ADMIN"

    async def test_rejects_legacy_global_roles(
        self, admin_client: AsyncClient, test_user: dict
    ):
        for role in ("ADMIN", "GM"):
            response = await admin_client.patch(
                f"/api/v1/admin/users/{test_user['id']}/role",
                json={"global_role": role},
            )
            assert response.status_code in (400, 422)

    async def test_demote_to_user(
        self, admin_client: AsyncClient, test_organizer: dict
    ):
        """Super admin can demote organizer to USER."""
        response = await admin_client.patch(
            f"/api/v1/admin/users/{test_organizer['id']}/role",
            json={"global_role": "USER"},
        )

        assert response.status_code == 200
        assert response.json()["global_role"] == "USER"

    async def test_cannot_demote_self(
        self, admin_client: AsyncClient, test_super_admin: dict
    ):
        """Super admin cannot demote themselves."""
        response = await admin_client.patch(
            f"/api/v1/admin/users/{test_super_admin['id']}/role",
            json={"global_role": "USER"},
        )

        assert response.status_code == 400
        assert "yourself" in response.json()["detail"]

    async def test_promote_forbidden_for_non_admin(
        self, auth_client: AsyncClient, test_user: dict
    ):
        """Non-admin users cannot change roles (#99)."""
        response = await auth_client.patch(
            f"/api/v1/admin/users/{test_user['id']}/role",
            json={"global_role": "SUPER_ADMIN"},
        )

        assert response.status_code == 403


class TestUpdateUserStatus:
    """Tests for PATCH /api/v1/admin/users/{id}/status"""

    async def test_deactivate_user(
        self, admin_client: AsyncClient, test_user: dict
    ):
        """Super admin can deactivate a user."""
        response = await admin_client.patch(
            f"/api/v1/admin/users/{test_user['id']}/status",
            json={"is_active": False},
        )

        assert response.status_code == 200
        assert response.json()["is_active"] is False

    async def test_reactivate_user(
        self, admin_client: AsyncClient, test_user: dict
    ):
        """Super admin can reactivate a user."""
        # First deactivate
        await admin_client.patch(
            f"/api/v1/admin/users/{test_user['id']}/status",
            json={"is_active": False},
        )

        # Then reactivate
        response = await admin_client.patch(
            f"/api/v1/admin/users/{test_user['id']}/status",
            json={"is_active": True},
        )

        assert response.status_code == 200
        assert response.json()["is_active"] is True

    async def test_cannot_deactivate_self(
        self, admin_client: AsyncClient, test_super_admin: dict
    ):
        """Super admin cannot deactivate themselves."""
        response = await admin_client.patch(
            f"/api/v1/admin/users/{test_super_admin['id']}/status",
            json={"is_active": False},
        )

        assert response.status_code == 400
        assert "yourself" in response.json()["detail"]


class TestUserOrganizationMemberships:
    """GET/PUT /api/v1/admin/users/{id}/organization-memberships"""

    async def test_sync_memberships(
        self,
        admin_client: AsyncClient,
        test_user: dict,
        test_organization: dict,
        second_test_user: dict,
    ):
        user_id = second_test_user["id"]
        put = await admin_client.put(
            f"/api/v1/admin/users/{user_id}/organization-memberships",
            json={
                "memberships": [
                    {
                        "organization_id": test_organization["id"],
                        "role": "GM",
                    }
                ]
            },
        )
        assert put.status_code == 200
        assert put.json()[0]["role"] == "GM"

        get = await admin_client.get(
            f"/api/v1/admin/users/{user_id}/organization-memberships"
        )
        assert get.status_code == 200
        assert len(get.json()) == 1

        replace = await admin_client.put(
            f"/api/v1/admin/users/{user_id}/organization-memberships",
            json={"memberships": []},
        )
        assert replace.status_code == 200
        assert replace.json() == []

    async def test_memberships_forbidden_for_org_admin(
        self,
        org_admin_client: AsyncClient,
        test_user: dict,
    ):
        response = await org_admin_client.get(
            f"/api/v1/admin/users/{test_user['id']}/organization-memberships"
        )
        assert response.status_code == 403


class TestPlatformStats:
    """Tests for GET /api/v1/admin/stats"""

    async def test_get_stats(
        self, admin_client: AsyncClient, test_organizer: dict, test_user: dict
    ):
        """Super admin can get platform statistics."""
        response = await admin_client.get("/api/v1/admin/stats")

        assert response.status_code == 200
        data = response.json()
        assert "users" in data
        assert "total" in data["users"]
        assert "by_role" in data["users"]

    async def test_stats_allowed_for_org_admin(self, org_admin_client: AsyncClient):
        """Org admin can access scoped platform stats."""
        response = await org_admin_client.get("/api/v1/admin/stats")

        assert response.status_code == 200
        assert "users" in response.json()
