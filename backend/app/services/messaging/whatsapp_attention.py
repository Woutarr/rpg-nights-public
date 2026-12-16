"""Needs-attention notifications for WhatsApp session drops."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import List
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import EmailMessage, get_email_backend
from app.domain.messaging.entity import OrgChannelIntegration
from app.domain.messaging.enums import IntegrationStatus, MessageChannel
from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.whatsapp_auth_store import WhatsappAuthStore

logger = logging.getLogger(__name__)


async def _recipient_emails(db: AsyncSession, organization_id: UUID) -> List[str]:
    emails: list[str] = []
    admins = await db.execute(
        select(User.email)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.role == OrganizationMembershipRole.ADMIN.value,
            User.is_active.is_(True),
        )
    )
    emails.extend(row[0] for row in admins.all() if row[0])

    super_admins = await db.execute(
        select(User.email).where(
            User.global_role == GlobalRole.SUPER_ADMIN,
            User.is_active.is_(True),
        )
    )
    emails.extend(row[0] for row in super_admins.all() if row[0])
    seen: set[str] = set()
    unique: list[str] = []
    for email in emails:
        if email.lower() not in seen:
            seen.add(email.lower())
            unique.append(email)
    return unique


async def handle_whatsapp_sidecar_event(
    db: AsyncSession,
    organization_id: UUID,
    event: str,
) -> None:
    repo = MessagingRepository(db)
    integration = await repo.get_integration(organization_id, MessageChannel.WHATSAPP)
    if not integration:
        return
    now = datetime.now(tz=ZoneInfo("UTC"))
    cfg = dict(integration.config or {})

    if event == "connected":
        integration.status = IntegrationStatus.CONNECTED.value
        integration.last_error = None
        integration.last_error_at = None
        cfg.pop("attention_notified_at", None)
        integration.config = cfg
        await db.commit()
        return

    if event not in ("disconnected", "logged_out"):
        await db.commit()
        return

    if event == "logged_out":
        # Unlinking from the app also logs out; that needs no attention.
        if integration.status == IntegrationStatus.REVOKED.value:
            return
        # WhatsApp has invalidated these creds; reusing them never yields a QR code.
        await WhatsappAuthStore(db).discard_session(organization_id)
        cfg.pop("phone_number", None)
        integration.config = dict(cfg)

    integration.status = IntegrationStatus.NEEDS_ATTENTION.value
    integration.last_error = f"WhatsApp session {event}"
    integration.last_error_at = now

    if not cfg.get("attention_notified_at"):
        org = await repo.get_organization(organization_id)
        org_name = org.name if org else str(organization_id)
        link = f"{settings.FRONTEND_URL}/admin/messaging"
        recipients = await _recipient_emails(db, organization_id)
        subject = f"[{org_name}] WhatsApp messaging needs attention"
        html = (
            f"<p>The WhatsApp session for <strong>{org_name}</strong> is no longer "
            f"connected ({event}). Open-seat digest posts to WhatsApp are paused "
            f"until an admin reconnects.</p>"
            f'<p><a href="{link}">Open messaging settings</a></p>'
        )
        backend = get_email_backend()
        if settings.EMAIL_ENABLED:
            for address in recipients:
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
                    logger.exception(
                        "Failed to send WhatsApp attention email to %s", address
                    )
        cfg["attention_notified_at"] = now.isoformat()
        integration.config = cfg

    await db.commit()


async def list_attention_for_user(db: AsyncSession, user: User) -> list[dict]:
    from app.services.organization_membership import OrganizationMembershipService

    repo = MessagingRepository(db)
    if user.global_role == GlobalRole.SUPER_ADMIN:
        integrations = await repo.list_integrations_needing_attention()
    else:
        org_ids = list(
            await OrganizationMembershipService(db).admin_organization_ids(user)
        )
        integrations = (
            await repo.list_integrations_needing_attention(org_ids) if org_ids else []
        )

    if user.global_role == GlobalRole.SUPER_ADMIN:
        setup_rows = await repo.list_setup_requested_integrations()
    else:
        org_ids_for_setup = list(
            await OrganizationMembershipService(db).admin_organization_ids(user)
        )
        setup_rows = (
            await repo.list_setup_requested_integrations(org_ids_for_setup)
            if org_ids_for_setup
            else []
        )

    if not integrations and not setup_rows:
        return []

    all_org_ids = list(
        {i.organization_id for i in integrations}
        | {i.organization_id for i in setup_rows}
    )
    org_result = await db.execute(
        select(Organization).where(Organization.id.in_(all_org_ids))
    )
    orgs = {o.id: o for o in org_result.scalars().all()}
    items: list[dict] = []
    for integration in integrations:
        org = orgs.get(integration.organization_id)
        items.append(
            {
                "organization_id": integration.organization_id,
                "organization_name": org.name if org else "",
                "organization_slug": org.slug if org else "",
                "channel": integration.channel,
                "status": integration.status,
                "attention_type": "NEEDS_ATTENTION",
                "last_error": integration.last_error,
                "last_error_at": integration.last_error_at,
            }
        )
    for integration in setup_rows:
        org = orgs.get(integration.organization_id)
        items.append(
            {
                "organization_id": integration.organization_id,
                "organization_name": org.name if org else "",
                "organization_slug": org.slug if org else "",
                "channel": MessageChannel.WHATSAPP.value,
                "status": "SETUP_REQUESTED",
                "attention_type": "SETUP_REQUESTED",
                "last_error": None,
                "last_error_at": None,
            }
        )
    return items