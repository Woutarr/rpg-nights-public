"""Super admin WhatsApp messaging operations."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import List
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import EmailMessage, get_email_backend
from app.domain.media.entity import AuditLog
from app.domain.messaging.enums import IntegrationStatus, MessageChannel, MessageType
from app.domain.messaging.schemas import MessagingOverviewRow, WhatsAppAdminTargetUpdate
from app.domain.organization.entity import Organization
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.whatsapp_integration_service import (
    WhatsAppIntegrationService,
    _derive_ui_status,
)
from app.services.messaging.whatsapp_mask import mask_phone_number


logger = logging.getLogger(__name__)


async def _email_org_admins(
    db: AsyncSession, organization_id: UUID, subject: str, html: str
) -> None:
    from app.domain.organization.entity import OrganizationMembership
    from app.domain.shared.entity import OrganizationMembershipRole

    if not settings.EMAIL_ENABLED:
        return
    backend = get_email_backend()
    result = await db.execute(
        select(User.email)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.role == OrganizationMembershipRole.ADMIN.value,
            User.is_active.is_(True),
        )
    )
    addresses = [row[0] for row in result.all() if row[0]]
    for address in addresses:
        try:
            await backend.send(
                EmailMessage(
                    to_email=address,
                    to_name=None,
                    subject=subject,
                    body_html=html,
                )
            )
        except Exception:
            logger.exception("Setup request email failed for %s", address)


class WhatsAppAdminService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = MessagingRepository(db)
        self._wa = WhatsAppIntegrationService(db)

    async def _audit(
        self, user: User, entity_id: UUID, old_data: dict, new_data: dict
    ) -> None:
        self.db.add(
            AuditLog(
                user_id=user.id,
                action="UPDATE",
                entity_type="org_channel_integration",
                entity_id=entity_id,
                old_data=old_data,
                new_data=new_data,
            )
        )

    async def overview(self) -> List[MessagingOverviewRow]:
        orgs = await self.db.execute(
            select(Organization)
            .where(Organization.archived_at.is_(None))
            .order_by(Organization.name))
        organizations = list(orgs.scalars().all())
        rows: list[MessagingOverviewRow] = []
        for org in organizations:
            wa = await self.repo.get_integration(org.id, MessageChannel.WHATSAPP)
            discord = await self.repo.get_integration(org.id, MessageChannel.DISCORD)
            wa_cfg = (wa.config or {}) if wa else {}
            wa_status = _derive_ui_status(wa) if wa else "NOT_CONFIGURED"
            last_run = await self.repo.get_latest_run(
                org.id, MessageType.OPEN_SEAT_DIGEST, channel=MessageChannel.INTERNAL
            )
            last_err = None
            if wa and wa.last_error:
                last_err = wa.last_error
            elif discord and discord.last_error:
                last_err = discord.last_error
            linked_by = None
            if wa and wa.configured_by_user_id:
                linked_by = await self._wa._resolve_user_name(wa.configured_by_user_id)
            rows.append(
                MessagingOverviewRow(
                    organization_id=org.id,
                    organization_name=org.name,
                    organization_slug=org.slug,
                    timezone=org.timezone,
                    whatsapp_ui_status=wa_status,
                    whatsapp_masked_phone=mask_phone_number(wa_cfg.get("phone_number")),
                    whatsapp_linked_by=linked_by,
                    discord_status=discord.status if discord else "NOT_CONNECTED",
                    discord_enabled=bool(discord and discord.enabled),
                    last_digest_date=last_run.run_local_date if last_run else None,
                    last_digest_outcome=last_run.outcome if last_run else None,
                    last_channel_error=last_err,
                )
            )
        return rows

    async def request_setup(self, organization_id: UUID, user: User) -> None:
        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        if integration.secret_encrypted:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="WhatsApp already linked",
            )
        now = datetime.now(tz=ZoneInfo("UTC"))
        cfg = dict(integration.config or {})
        cfg["setup_requested_at"] = now.isoformat()
        cfg["setup_requested_by_user_id"] = str(user.id)
        integration.config = cfg
        await self._audit(
            user,
            integration.id,
            {},
            {"setup_requested": True},
        )
        org = await self.repo.get_organization(organization_id)
        org_name = org.name if org else "Organisation"
        link = f"{settings.FRONTEND_URL}/admin/messaging"
        await _email_org_admins(
            self.db,
            organization_id,
            f"[{org_name}] WhatsApp setup requested",
            f"<p>A platform admin requested WhatsApp messaging setup for "
            f"<strong>{org_name}</strong>.</p><p><a href=\"{link}\">Open messaging settings</a></p>",
        )
        await self.db.commit()

    async def cancel_setup_request(self, organization_id: UUID, user: User) -> None:
        integration = await self.repo.get_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        if not integration:
            raise HTTPException(status_code=404, detail="Integration not found")
        cfg = dict(integration.config or {})
        cfg.pop("setup_requested_at", None)
        cfg.pop("setup_requested_by_user_id", None)
        integration.config = cfg
        await self._audit(user, integration.id, {"setup_requested": True}, {})
        await self.db.commit()

    async def revoke(self, organization_id: UUID, user: User):
        return await self._wa.unlink(organization_id, user)

    async def set_override_opt_out(self, organization_id: UUID, user: User):
        integration = await self.repo.ensure_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        now = datetime.now(tz=ZoneInfo("UTC"))
        cfg = dict(integration.config or {})
        cfg["opted_out_by_override"] = True
        cfg["opted_out_override_at"] = now.isoformat()
        cfg["opted_out_override_by_user_id"] = str(user.id)
        integration.config = cfg
        integration.enabled = False
        await self._audit(
            user,
            integration.id,
            {"enabled": integration.enabled},
            {"override_opted_out": True},
        )
        await self.db.commit()
        return await self._wa.get_whatsapp(organization_id, viewer=user)

    async def update_target(
        self,
        organization_id: UUID,
        payload: WhatsAppAdminTargetUpdate,
        user: User,
    ):
        data = payload.model_dump(exclude_unset=True)
        if "local_send_time" in data:
            schedule = await self.repo.ensure_schedule(organization_id)
            schedule.local_send_time = data["local_send_time"]
            schedule.updated_by_user_id = user.id

        if data.get("group_jid"):
            await self._wa.select_group(
                organization_id,
                group_jid=data["group_jid"],
                group_name=data.get("group_name"),
                community_jid=data.get("community_jid"),
                user=user,
            )
        await self.db.commit()
        return await self._wa.get_whatsapp(organization_id, viewer=user)