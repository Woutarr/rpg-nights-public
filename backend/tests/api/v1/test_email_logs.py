"""Super-admin email log API."""
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import EmailLog


class TestEmailLogsApi:
    async def test_list_superadmin_only(
        self,
        admin_client: AsyncClient,
        org_admin_client: AsyncClient,
        db_session: AsyncSession,
    ):
        db_session.add(
            EmailLog(
                to_email="player@example.com",
                to_name="Player",
                subject="Booking confirmed",
                status="accepted",
                backend="smtp",
            )
        )
        await db_session.commit()

        denied = await org_admin_client.get("/api/v1/admin/email-logs")
        assert denied.status_code == 403

        ok = await admin_client.get("/api/v1/admin/email-logs")
        assert ok.status_code == 200
        data = ok.json()
        assert data["total"] >= 1
        item = data["items"][0]
        assert item["to_email"] == "player@example.com"
        assert item["subject"] == "Booking confirmed"
        assert item["status"] == "accepted"
        assert "body" not in item
        assert "body_html" not in item