"""
Tests for Organization API endpoints.
"""
import pytest
from httpx import AsyncClient


class TestListOrganizations:
    """Tests for GET /api/v1/organizations/"""

    async def test_list_empty(self, admin_client: AsyncClient):
        """Empty list returns 200 with empty array."""
        response = await admin_client.get("/api/v1/organizations/")

        assert response.status_code == 200
        assert response.json() == []

    async def test_list_with_data(self, admin_client: AsyncClient):
        """List returns created organizations."""
        payload = {
            "name": "Test Org",
            "slug": "test-org",
            "contact_email": "test@example.com",
        }
        await admin_client.post("/api/v1/organizations/", json=payload)

        response = await admin_client.get("/api/v1/organizations/")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "Test Org"


class TestCreateOrganization:
    """Tests for POST /api/v1/organizations/"""

    async def test_create_success(self, admin_client: AsyncClient):
        """Create returns 201 with created entity."""
        payload = {
            "name": "Convention JdR France",
            "slug": "conv-jdr-france",
            "contact_email": "contact@convjdr.fr",
            "legal_registration_number": "SIRET123456",
        }

        response = await admin_client.post("/api/v1/organizations/", json=payload)

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Convention JdR France"
        assert data["slug"] == "conv-jdr-france"
        assert data["contact_email"] == "contact@convjdr.fr"
        assert "id" in data
        assert "created_at" in data

    async def test_create_minimal(self, admin_client: AsyncClient):
        """Create with only required fields."""
        payload = {
            "name": "Minimal Org",
            "slug": "minimal-org",
        }

        response = await admin_client.post("/api/v1/organizations/", json=payload)

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Minimal Org"
        assert data["contact_email"] is None

    async def test_create_duplicate_slug(self, admin_client: AsyncClient):
        """Duplicate slug returns 409 Conflict."""
        payload = {
            "name": "Org 1",
            "slug": "same-slug",
        }

        response1 = await admin_client.post("/api/v1/organizations/", json=payload)
        assert response1.status_code == 201

        payload["name"] = "Org 2"
        response2 = await admin_client.post("/api/v1/organizations/", json=payload)

        assert response2.status_code == 409
        assert "already exists" in response2.json()["detail"]

    async def test_create_invalid_slug(self, admin_client: AsyncClient):
        """Invalid slug format returns 422."""
        payload = {
            "name": "Bad Slug Org",
            "slug": "Invalid Slug!",  # Spaces and special chars not allowed
        }

        response = await admin_client.post("/api/v1/organizations/", json=payload)

        assert response.status_code == 422

    async def test_create_invalid_email(self, admin_client: AsyncClient):
        """Invalid email format returns 422."""
        payload = {
            "name": "Bad Email Org",
            "slug": "bad-email-org",
            "contact_email": "not-an-email",
        }

        response = await admin_client.post("/api/v1/organizations/", json=payload)

        assert response.status_code == 422


class TestGetOrganization:
    """Tests for GET /api/v1/organizations/{id}"""

    async def test_get_success(self, admin_client: AsyncClient):
        """Get existing organization returns 200."""
        payload = {
            "name": "Get Test",
            "slug": "get-test",
        }
        create_response = await admin_client.post("/api/v1/organizations/", json=payload)
        org_id = create_response.json()["id"]

        response = await admin_client.get(f"/api/v1/organizations/{org_id}")

        assert response.status_code == 200
        assert response.json()["name"] == "Get Test"

    async def test_get_not_found(self, admin_client: AsyncClient):
        """Get non-existent organization returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await admin_client.get(f"/api/v1/organizations/{fake_id}")

        assert response.status_code == 404
        assert response.json()["detail"] == "Organization not found"


class TestUpdateOrganization:
    """Tests for PUT /api/v1/organizations/{id}"""

    async def test_update_success(self, admin_client: AsyncClient):
        """Update returns 200 with updated entity."""
        payload = {
            "name": "Before Update",
            "slug": "update-test",
        }
        create_response = await admin_client.post("/api/v1/organizations/", json=payload)
        org_id = create_response.json()["id"]

        update_payload = {
            "name": "After Update",
            "contact_email": "new@example.com",
        }
        response = await admin_client.put(
            f"/api/v1/organizations/{org_id}", json=update_payload
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "After Update"
        assert data["contact_email"] == "new@example.com"
        assert data["slug"] == "update-test"  # Unchanged
        assert data["updated_at"] is not None

    async def test_update_not_found(self, admin_client: AsyncClient):
        """Update non-existent organization returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await admin_client.put(
            f"/api/v1/organizations/{fake_id}",
            json={"name": "Whatever"},
        )

        assert response.status_code == 404


class TestDeleteOrganization:
    """Tests for DELETE /api/v1/organizations/{id}"""

    async def test_delete_active_organisation_is_rejected(
        self, admin_client: AsyncClient
    ):
        """Only long-archived organisations can be deleted."""
        payload = {
            "name": "To Delete",
            "slug": "delete-test",
        }
        create_response = await admin_client.post("/api/v1/organizations/", json=payload)
        org_id = create_response.json()["id"]

        response = await admin_client.delete(
            f"/api/v1/organizations/{org_id}", params={"confirm_slug": "delete-test"}
        )

        assert response.status_code == 409
        get_response = await admin_client.get(f"/api/v1/organizations/{org_id}")
        assert get_response.status_code == 200

    async def test_delete_not_found(self, admin_client: AsyncClient):
        """Delete non-existent organization returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await admin_client.delete(
            f"/api/v1/organizations/{fake_id}", params={"confirm_slug": "nope"}
        )

        assert response.status_code == 404


class TestOrganizationBySlug:
    """Tests for GET /api/v1/organizations/by-slug/{slug}"""

    async def test_get_by_slug_public(self, admin_client: AsyncClient):
        payload = {"name": "Slug Org", "slug": "slug-org"}
        create = await admin_client.post("/api/v1/organizations/", json=payload)
        assert create.status_code == 201

        response = await admin_client.get("/api/v1/organizations/by-slug/slug-org")
        assert response.status_code == 200
        data = response.json()
        assert data["slug"] == "slug-org"
        assert data["name"] == "Slug Org"
        assert "is_public" in data

    async def test_get_by_slug_private(self, admin_client: AsyncClient):
        payload = {"name": "Private Slug", "slug": "private-slug-org"}
        create = await admin_client.post("/api/v1/organizations/", json=payload)
        org_id = create.json()["id"]
        await admin_client.patch(
            f"/api/v1/organizations/{org_id}/public",
            json={"is_public": False},
        )

        response = await admin_client.get(
            "/api/v1/organizations/by-slug/private-slug-org"
        )
        assert response.status_code == 200
        assert response.json()["is_public"] is False

    async def test_get_by_slug_not_found(self, client: AsyncClient):
        response = await client.get("/api/v1/organizations/by-slug/does-not-exist")
        assert response.status_code == 404


class TestJoinOrganizationBySlug:
    """Tests for POST /api/v1/organizations/by-slug/{slug}/join"""

    async def test_join_creates_membership(
        self, client: AsyncClient, db_session, admin_client: AsyncClient
    ):
        from app.domain.user.entity import User
        from app.core.security import get_password_hash
        from app.domain.shared.entity import GlobalRole
        from uuid import uuid4

        payload = {"name": "Join Org", "slug": "join-org"}
        await admin_client.post("/api/v1/organizations/", json=payload)

        user = User(
            id=uuid4(),
            email="joiner@example.com",
            hashed_password=get_password_hash("password123"),
            global_role=GlobalRole.USER,
            is_active=True,
        )
        db_session.add(user)
        await db_session.commit()

        from app.core.security import create_access_token

        token = create_access_token(subject=str(user.id))
        response = await client.post(
            "/api/v1/organizations/by-slug/join-org/join",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "MEMBER"
        assert data["already_member"] is False

        again = await client.post(
            "/api/v1/organizations/by-slug/join-org/join",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert again.status_code == 200
        assert again.json()["already_member"] is True


class TestReservedOrganizationSlugs:
    """Reserved slugs cannot be used when creating organisations."""

    async def test_create_reserved_slug_rejected(self, admin_client: AsyncClient):
        payload = {"name": "Bad", "slug": "admin"}
        response = await admin_client.post("/api/v1/organizations/", json=payload)
        assert response.status_code == 422


class TestOrganizationProfile:
    """PATCH /api/v1/organizations/{id}/profile (org admin)."""

    async def test_org_admin_updates_name_and_slug(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
    ):
        org_id = test_organization["id"]
        response = await org_admin_client.patch(
            f"/api/v1/organizations/{org_id}/profile",
            json={"name": "Renamed Club"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Renamed Club"
        assert data["slug"] == "renamed-club"

    async def test_forbidden_for_org_admin_on_other_org(
        self, org_admin_client: AsyncClient, admin_client: AsyncClient
    ):
        other = await admin_client.post(
            "/api/v1/organizations/",
            json={"name": "Other", "slug": "other-org-profile"},
        )
        assert other.status_code == 201
        other_id = other.json()["id"]
        response = await org_admin_client.patch(
            f"/api/v1/organizations/{other_id}/profile",
            json={"name": "Hack"},
        )
        assert response.status_code == 403


class TestOrganizationWaitlist:
    """PATCH /api/v1/organizations/{id}/waitlist (org admin)."""

    async def test_org_admin_updates_waitlist(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
    ):
        org_id = test_organization["id"]
        response = await org_admin_client.patch(
            f"/api/v1/organizations/{org_id}/waitlist",
            json={"max_waitlist": 42},
        )
        assert response.status_code == 200
        assert response.json()["max_waitlist"] == 42

    async def test_rejects_above_ceiling(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
    ):
        org_id = test_organization["id"]
        response = await org_admin_client.patch(
            f"/api/v1/organizations/{org_id}/waitlist",
            json={"max_waitlist": 100},
        )
        assert response.status_code == 422

    async def test_forbidden_for_org_admin_on_other_org(
        self, org_admin_client: AsyncClient, admin_client: AsyncClient
    ):
        other = await admin_client.post(
            "/api/v1/organizations/",
            json={"name": "Other WL", "slug": "other-org-waitlist"},
        )
        assert other.status_code == 201
        other_id = other.json()["id"]
        response = await org_admin_client.patch(
            f"/api/v1/organizations/{other_id}/waitlist",
            json={"max_waitlist": 5},
        )
        assert response.status_code == 403


class TestOrganizationMemberRoleAssignment:
    """Org ADMINs may assign any org role (including ADMIN) within their own org."""

    async def test_org_admin_adds_member_as_admin(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        second_test_user: dict,
    ):
        org_id = test_organization["id"]
        response = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"user_id": second_test_user["id"], "role": "ADMIN"},
        )
        assert response.status_code == 201
        assert response.json()["role"] == "ADMIN"

    async def test_org_admin_promotes_existing_member_to_admin(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        second_test_user: dict,
    ):
        org_id = test_organization["id"]
        added = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"user_id": second_test_user["id"], "role": "MEMBER"},
        )
        assert added.status_code == 201

        response = await org_admin_client.patch(
            f"/api/v1/organizations/{org_id}/members/{second_test_user['id']}",
            json={"role": "ADMIN"},
        )
        assert response.status_code == 200
        assert response.json()["role"] == "ADMIN"

    async def test_forbidden_to_assign_admin_on_other_org(
        self,
        org_admin_client: AsyncClient,
        admin_client: AsyncClient,
        second_test_user: dict,
    ):
        other = await admin_client.post(
            "/api/v1/organizations/",
            json={"name": "Other Roles", "slug": "other-org-roles"},
        )
        assert other.status_code == 201
        other_id = other.json()["id"]
        response = await org_admin_client.post(
            f"/api/v1/organizations/{other_id}/members",
            json={"user_id": second_test_user["id"], "role": "ADMIN"},
        )
        assert response.status_code == 403


class TestOrganizationMemberInviteByEmail:
    """Adding an email with no account invites the person and adds the membership."""

    async def test_unknown_email_creates_invite_and_membership(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        db_session,
        monkeypatch,
    ):
        from unittest.mock import AsyncMock, MagicMock

        from sqlalchemy import select

        from app.core.config import settings
        from app.domain.organization.entity import OrganizationMembership
        from app.domain.user.entity import User

        send = AsyncMock(return_value=True)
        backend = MagicMock(send=send)
        monkeypatch.setattr(settings, "EMAIL_ENABLED", True)
        monkeypatch.setattr(
            "app.services.admin_user_service.get_email_backend", lambda: backend
        )

        org_id = test_organization["id"]
        response = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": "  New.Admin@Example.org ", "role": "ADMIN"},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["invited"] is True
        assert body["invite_pending"] is True
        assert body["role"] == "ADMIN"
        assert body["email"] == "new.admin@example.org"

        user = (
            await db_session.execute(select(User).where(User.email == "new.admin@example.org"))
        ).scalar_one()
        assert user.email_verified is False
        assert user.invited_at is not None
        assert user.password_reset_token
        membership = (
            await db_session.execute(
                select(OrganizationMembership).where(OrganizationMembership.user_id == user.id)
            )
        ).scalar_one()
        assert str(membership.organization_id) == org_id
        assert membership.role == "ADMIN"

        send.assert_awaited_once()
        message = send.await_args.args[0]
        assert message.to_email == "new.admin@example.org"
        assert "accept-invite?token=" in message.body_html

        listed = await org_admin_client.get(f"/api/v1/organizations/{org_id}/members")
        pending = [m for m in listed.json() if m["email"] == "new.admin@example.org"]
        assert pending and pending[0]["invite_pending"] is True

    async def test_existing_email_is_added_case_insensitively_without_invite(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
        second_test_user: dict,
        monkeypatch,
    ):
        from unittest.mock import MagicMock

        backend = MagicMock()
        monkeypatch.setattr(
            "app.services.admin_user_service.get_email_backend", lambda: backend
        )
        org_id = test_organization["id"]
        response = await org_admin_client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": second_test_user["email"].upper(), "role": "GM"},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["invited"] is False
        assert body["user_id"] == second_test_user["id"]
        assert body["role"] == "GM"
        backend.send.assert_not_called()

    async def test_invite_not_allowed_on_other_org(
        self,
        org_admin_client: AsyncClient,
        admin_client: AsyncClient,
        db_session,
    ):
        from sqlalchemy import select

        from app.domain.user.entity import User

        other = await admin_client.post(
            "/api/v1/organizations/",
            json={"name": "Other Invite", "slug": "other-org-invite"},
        )
        assert other.status_code == 201
        response = await org_admin_client.post(
            f"/api/v1/organizations/{other.json()['id']}/members",
            json={"email": "stranger@example.org", "role": "MEMBER"},
        )
        assert response.status_code == 403
        found = await db_session.execute(
            select(User).where(User.email == "stranger@example.org")
        )
        assert found.scalar_one_or_none() is None

    async def test_unknown_user_id_returns_clear_404(
        self,
        org_admin_client: AsyncClient,
        test_organization: dict,
    ):
        from uuid import uuid4

        response = await org_admin_client.post(
            f"/api/v1/organizations/{test_organization['id']}/members",
            json={"user_id": str(uuid4()), "role": "MEMBER"},
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "No account found for this user"
