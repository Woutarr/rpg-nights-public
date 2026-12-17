"""WhatsApp integration configuration, linking, and test sends."""
from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import AuditLog
from app.domain.messaging.enums import IntegrationStatus, MessageChannel, MessageType
from app.domain.messaging.schemas import (
    WhatsAppGroupCandidate,
    WhatsAppGroupList,
    WhatsAppIntegrationRead,
    WhatsAppIntegrationUpdate,
    WhatsAppLinkStart,
    WhatsAppLinkStatus,
    WhatsAppTestResult,
)
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.test_send_log import record_test_send
from app.infrastructure.whatsapp_client import WhatsAppSidecarClient, WhatsAppSidecarError
from app.services.messaging.digest_renderer import render_open_seat_digest
from app.services.messaging.whatsapp.dispatcher import WhatsAppDispatcher
from app.services.messaging.whatsapp_auth_store import WhatsappAuthStore
from app.services.messaging.whatsapp_mask import mask_phone_number
from app.services.organization_membership import OrganizationMembershipService


def _derive_ui_status(integration) -> str:
    cfg = integration.config or {}
    if cfg.get("revoked_at"):
        return "REVOKED"
    if integration.status == IntegrationStatus.NEEDS_ATTENTION.value:
        return "NEEDS_ATTENTION"
    if not integration.secret_encrypted and cfg.get("setup_requested_at"):
        return "SETUP_REQUESTED"
    if not integration.secret_encrypted:
        return "NOT_CONFIGURED"
    was_linked = (
        integration.status == IntegrationStatus.CONNECTED.value
        or bool(cfg.get("phone_number"))
        or bool(cfg.get("opted_out_by_override"))
    )
    if integration.enabled and integration.status == IntegrationStatus.CONNECTED.value:
        return "LINKED"
    if was_linked and not integration.enabled:
        return "OPTED_OUT"
    if was_linked:
        return "LINKED"
    return "NOT_CONFIGURED"


class WhatsAppIntegrationService:
    def __init__(
        self,
        db: AsyncSession,
        *,
        sidecar: WhatsAppSidecarClient | None = None,
    ) -> None:
        self.db = db
        self.repo = MessagingRepository(db)
        self._sidecar = sidecar or WhatsAppSidecarClient()
        self._auth = WhatsappAuthStore(db)

    async def _integration(self, organization_id: UUID):
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        return await self.repo.ensure_integration(
            organization_id, MessageChannel.WHATSAPP
        )

    async def _resolve_user_name(self, user_id: Optional[UUID]) -> Optional[str]:
        if not user_id:
            return None
        from sqlalchemy import select

        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        return user.full_name if user else None

    async def _to_read(
        self,
        integration,
        *,
        viewer: Optional[User] = None,
    ) -> WhatsAppIntegrationRead:
        cfg = integration.config or {}
        raw_phone = cfg.get("phone_number")
        show_full = False
        if viewer and integration.organization_id:
            if viewer.global_role == GlobalRole.SUPER_ADMIN:
                show_full = True
            else:
                show_full = await OrganizationMembershipService(
                    self.db
                ).can_manage_org(viewer, integration.organization_id)

        linked_by_id = integration.configured_by_user_id or (
            UUID(cfg["disclosure_ack_user_id"])
            if cfg.get("disclosure_ack_user_id")
            else None
        )
        if linked_by_id and isinstance(linked_by_id, str):
            from uuid import UUID as UUIDType

            linked_by_id = UUIDType(linked_by_id)

        setup_by_id = None
        if cfg.get("setup_requested_by_user_id"):
            from uuid import UUID as UUIDType

            setup_by_id = UUIDType(cfg["setup_requested_by_user_id"])

        return WhatsAppIntegrationRead(
            enabled=integration.enabled,
            status=integration.status,
            ui_status=_derive_ui_status(integration),
            disclosure_acknowledged=bool(cfg.get("disclosure_ack_at")),
            disclosure_ack_at=cfg.get("disclosure_ack_at"),
            phone_number=raw_phone if show_full else None,
            masked_phone=mask_phone_number(raw_phone),
            group_jid=cfg.get("group_jid"),
            group_name=cfg.get("group_name"),
            community_jid=cfg.get("community_jid"),
            last_success_at=integration.last_success_at,
            last_error=integration.last_error,
            last_error_at=integration.last_error_at,
            configured_by_user_id=integration.configured_by_user_id,
            configured_at=integration.configured_at,
            linked_by_name=await self._resolve_user_name(linked_by_id),
            setup_requested_at=cfg.get("setup_requested_at"),
            setup_requested_by_name=await self._resolve_user_name(setup_by_id),
            override_opted_out=bool(cfg.get("opted_out_by_override")),
        )

    async def _write_audit(
        self,
        user: User,
        organization_id: UUID,
        entity_id: UUID,
        old_data: dict,
        new_data: dict,
    ) -> None:
        from app.services.audit_service import sanitize_audit_data

        self.db.add(
            AuditLog(
                user_id=user.id,
                organization_id=organization_id,
                action="UPDATE",
                entity_type="org_channel_integration",
                entity_id=entity_id,
                old_data=sanitize_audit_data(old_data),
                new_data=sanitize_audit_data(new_data),
            )
        )

    async def get_whatsapp(
        self, organization_id: UUID, *, viewer: Optional[User] = None
    ) -> WhatsAppIntegrationRead:
        integration = await self._integration(organization_id)
        await self.db.commit()
        return await self._to_read(integration, viewer=viewer)

    async def acknowledge_disclosure(
        self, organization_id: UUID, user: User
    ) -> WhatsAppIntegrationRead:
        integration = await self._integration(organization_id)
        cfg = dict(integration.config or {})
        now = datetime.now(tz=ZoneInfo("UTC"))
        cfg["disclosure_ack_user_id"] = str(user.id)
        cfg["disclosure_ack_at"] = now.isoformat()
        integration.config = cfg
        integration.configured_by_user_id = user.id
        integration.configured_at = now
        await self._write_audit(
            user,
            organization_id,
            integration.id,
            {},
            {"disclosure_acknowledged": True},
        )
        await self.db.commit()
        await self.db.refresh(integration)
        return await self._to_read(integration)

    async def start_link(
        self, organization_id: UUID, payload: WhatsAppLinkStart, user: User
    ) -> WhatsAppLinkStatus:
        integration = await self._integration(organization_id)
        cfg = integration.config or {}
        if not cfg.get("disclosure_ack_at"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Disclosure must be acknowledged first",
            )
        # ERROR only means a send failed, so that session is still worth keeping.
        if integration.status not in (
            IntegrationStatus.CONNECTED.value,
            IntegrationStatus.ERROR.value,
        ):
            await self._auth.discard_session(organization_id)
            cfg = dict(cfg)
            cfg.pop("phone_number", None)
            cfg.pop("revoked_at", None)
            integration.config = cfg
            integration.status = IntegrationStatus.NOT_CONNECTED.value
            # Commit first: the sidecar reads the creds while handling the request.
            await self.db.commit()
        try:
            data = await self._sidecar.start_link(
                str(organization_id),
                method=payload.method,
                phone=payload.phone,
            )
        except WhatsAppSidecarError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        integration.configured_by_user_id = user.id
        integration.configured_at = datetime.now(tz=ZoneInfo("UTC"))
        await self.db.commit()
        return WhatsAppLinkStatus.model_validate(data)

    async def link_status(self, organization_id: UUID) -> WhatsAppLinkStatus:
        await self._integration(organization_id)
        try:
            data = await self._sidecar.get_session(str(organization_id))
        except WhatsAppSidecarError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        integration = await self.repo.get_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        if integration and data.get("state") == "linked" and data.get("phone"):
            cfg = dict(integration.config or {})
            cfg["phone_number"] = data.get("phone")
            integration.config = cfg
            integration.status = IntegrationStatus.CONNECTED.value
            await self.db.commit()
        return WhatsAppLinkStatus.model_validate(data)

    def _pick_announce_group(
        self, groups: List[dict[str, Any]]
    ) -> tuple[Optional[dict], List[dict]]:
        announce = [g for g in groups if g.get("isCommunityAnnounce")]
        if len(announce) == 1:
            return announce[0], []
        return None, announce if announce else groups

    async def list_groups(self, organization_id: UUID) -> WhatsAppGroupList:
        await self._integration(organization_id)
        try:
            data = await self._sidecar.list_groups(str(organization_id))
        except WhatsAppSidecarError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        raw_groups = data.get("groups") or []
        auto, candidates_raw = self._pick_announce_group(raw_groups)
        candidates = [
            WhatsAppGroupCandidate.model_validate(g) for g in candidates_raw
        ]
        auto_pick = (
            WhatsAppGroupCandidate.model_validate(auto) if auto else None
        )
        return WhatsAppGroupList(auto_selected=auto_pick, candidates=candidates)

    async def select_group(
        self,
        organization_id: UUID,
        *,
        group_jid: str,
        group_name: Optional[str],
        community_jid: Optional[str],
        user: User,
    ) -> WhatsAppIntegrationRead:
        integration = await self._integration(organization_id)
        try:
            data = await self._sidecar.list_groups(str(organization_id))
        except WhatsAppSidecarError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        groups = {g["jid"]: g for g in (data.get("groups") or [])}
        selected = groups.get(group_jid)
        if not selected:
            raise HTTPException(status_code=400, detail="Unknown group")
        if not selected.get("selfIsAdmin"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Linked number must be an admin of the selected group",
            )

        cfg = dict(integration.config or {})
        old = {
            "group_jid": cfg.get("group_jid"),
            "group_name": cfg.get("group_name"),
        }
        cfg["group_jid"] = group_jid
        cfg["group_name"] = group_name or selected.get("name")
        if community_jid or selected.get("linkedParent"):
            cfg["community_jid"] = community_jid or selected.get("linkedParent")
        integration.config = cfg
        integration.configured_by_user_id = user.id
        integration.configured_at = datetime.now(tz=ZoneInfo("UTC"))
        await self._write_audit(
            user,
            organization_id,
            integration.id,
            old,
            {"group_jid": group_jid, "group_name": cfg["group_name"]},
        )
        await self.db.commit()
        await self.db.refresh(integration)
        return await self._to_read(integration)

    async def update_whatsapp(
        self,
        organization_id: UUID,
        payload: WhatsAppIntegrationUpdate,
        user: User,
    ) -> WhatsAppIntegrationRead:
        integration = await self._integration(organization_id)
        data = payload.model_dump(exclude_unset=True)
        if "enabled" in data:
            if data["enabled"] and not integration.secret_encrypted:
                raise HTTPException(
                    status_code=400,
                    detail="Link WhatsApp before enabling",
                )
            cfg = dict(integration.config or {})
            old_override = cfg.get("opted_out_by_override")
            integration.enabled = data["enabled"]
            integration.configured_by_user_id = user.id
            integration.configured_at = datetime.now(tz=ZoneInfo("UTC"))
            if data["enabled"] and old_override:
                cfg.pop("opted_out_by_override", None)
                cfg.pop("opted_out_override_at", None)
                cfg.pop("opted_out_override_by_user_id", None)
                integration.config = cfg
                await self._write_audit(
                    user,
                    organization_id,
                    integration.id,
                    {"override_opted_out": True},
                    {"override_opted_out": False, "enabled_by_org_admin": True},
                )
        await self.db.commit()
        await self.db.refresh(integration)
        return await self._to_read(integration, viewer=user)

    async def send_test(
        self,
        organization_id: UUID,
        messaging_service,
    ) -> WhatsAppTestResult:
        org = await self.repo.get_organization(organization_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        integration = await self.repo.get_integration(
            organization_id, MessageChannel.WHATSAPP
        )
        if not integration or not integration.secret_encrypted:
            raise HTTPException(status_code=400, detail="WhatsApp not linked")

        now_utc = datetime.now(tz=ZoneInfo("UTC"))
        local_date = now_utc.astimezone(ZoneInfo(org.timezone)).date().isoformat()
        message_type = MessageType.OPEN_SEAT_DIGEST
        digest, _org = await messaging_service.build_preview_digest(
            organization_id, message_type, now_utc=now_utc
        )
        schedule = await messaging_service.repo.ensure_schedule(
            organization_id, message_type
        )
        cfg = integration.config or {}
        jid = schedule.whatsapp_group_jid or cfg.get("group_jid")
        if not jid:
            raise HTTPException(
                status_code=400,
                detail="Choose a WhatsApp group on the message schedule",
            )
        languages = list(schedule.languages or [])
        dispatcher = WhatsAppDispatcher(client=self._sidecar)
        if digest.is_empty or not languages:
            body = f"WhatsApp is connected for {org.name}"
        else:
            parts = dispatcher.render(digest, languages)
            body = "\n\n".join(parts)
        prefix = f"[Test] {local_date}\n\n"
        text = f"{prefix}{body}"
        if len(text) > 4096:
            text = text[:4093] + "..."

        try:
            await self._sidecar.send_message(
                str(organization_id),
                jid=jid,
                text=text,
            )
            integration.status = IntegrationStatus.CONNECTED.value
            integration.last_success_at = now_utc
            integration.last_error = None
            integration.last_error_at = None
            await record_test_send(
                self.repo,
                organization_id=organization_id,
                channel=MessageChannel.WHATSAPP,
                tz_name=org.timezone,
                content=text,
                error=None,
                now_utc=now_utc,
            )
            await self.db.commit()
            return WhatsAppTestResult(ok=True, error=None)
        except (WhatsAppSidecarError, httpx.HTTPError) as exc:
            # Network failures (sidecar down, timeout) must be logged too.
            integration.status = IntegrationStatus.ERROR.value
            integration.last_error = str(exc)
            integration.last_error_at = now_utc
            await record_test_send(
                self.repo,
                organization_id=organization_id,
                channel=MessageChannel.WHATSAPP,
                tz_name=org.timezone,
                content=text,
                error=str(exc),
                now_utc=now_utc,
            )
            await self.db.commit()
            return WhatsAppTestResult(ok=False, error=str(exc))

    async def unlink(self, organization_id: UUID, user: User) -> WhatsAppIntegrationRead:
        integration = await self._integration(organization_id)
        try:
            await self._sidecar.logout(str(organization_id))
        except WhatsAppSidecarError:
            pass
        await self._auth.clear_keys(organization_id)
        integration.secret_encrypted = None
        integration.enabled = False
        cfg = dict(integration.config or {})
        cfg["revoked_at"] = datetime.now(tz=ZoneInfo("UTC")).isoformat()
        for key in ("group_jid", "group_name", "community_jid", "phone_number"):
            cfg.pop(key, None)
        integration.config = cfg
        integration.status = IntegrationStatus.REVOKED.value
        integration.configured_by_user_id = user.id
        integration.configured_at = datetime.now(tz=ZoneInfo("UTC"))
        await self._write_audit(
            user,
            organization_id,
            integration.id,
            {"has_session": True},
            {"unlinked": True},
        )
        await self.db.commit()
        await self.db.refresh(integration)
        return await self._to_read(integration)