"""Org-scoped audit log reads."""
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.audit_service import AuditService


class TestAuditLogsApi:
    async def test_org_audit_superadmin_only(
        self,
        admin_client: AsyncClient,
        auth_client: AsyncClient,
        db_session: AsyncSession,
        test_organization: dict,
        test_super_admin: dict,
    ):
        org_id = UUID(test_organization["id"])
        await AuditService(db_session).record_org_action(
            actor_id=UUID(test_super_admin["id"]),
            organization_id=org_id,
            action="UPDATE",
            entity_type="organization",
            entity_id=org_id,
            new_data={"is_public": True},
        )
        await db_session.commit()

        denied = await auth_client.get(
            f"/api/v1/admin/audit/organization/{org_id}"
        )
        assert denied.status_code == 403

        ok = await admin_client.get(
            f"/api/v1/admin/audit/organization/{org_id}"
        )
        assert ok.status_code == 200
        items = ok.json()["items"]
        assert len(items) >= 1
        assert all(i["organization_id"] == str(org_id) for i in items)