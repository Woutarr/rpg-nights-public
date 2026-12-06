"""Password reset token issuance and reset emails."""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import EmailMessage, get_email_backend
from app.core.i18n import parse_stored_locale_from_header, resolve_email_locale, resolve_ui_locale
from app.core.templates import render_password_reset
from app.domain.shared.entity import GlobalRole
from app.domain.user.entity import User
from app.services.audit_service import AuditService
from app.services.organization_membership import OrganizationMembershipService


def is_pending_invite(user: User) -> bool:
    """User was invited but has not completed accept-invite / first login."""
    return bool(user.invited_at and not user.email_verified and user.last_login is None)


def assert_eligible_for_password_reset(user: User) -> None:
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is inactive",
        )
    if is_pending_invite(user):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has a pending invitation; resend the invite instead",
        )


async def send_password_reset_email(
    db: AsyncSession,
    user: User,
    *,
    accept_language: Optional[str] = None,
    require_email_delivery: bool = False,
) -> None:
    """
    Generate a reset token and email the user a reset link.

    When require_email_delivery is True (admin-triggered), EMAIL_ENABLED must be set
    and the send must succeed before the token is persisted.
    """
    if not user.is_active:
        return

    token = secrets.token_urlsafe(48)[:64]
    now = datetime.now(timezone.utc)

    header_locale = parse_stored_locale_from_header(accept_language)
    email_locale = resolve_email_locale(user.locale or header_locale)
    ui_locale = resolve_ui_locale(user.locale or header_locale)
    reset_url = f"{settings.FRONTEND_URL}/{ui_locale}/auth/reset-password?token={token}"

    subject, html_body = render_password_reset(
        locale=email_locale,
        reset_url=reset_url,
        user_name=user.full_name,
    )

    if require_email_delivery:
        if not settings.EMAIL_ENABLED:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Email delivery is not enabled",
            )
        email_backend = get_email_backend()
        message = EmailMessage(
            to_email=user.email,
            to_name=user.full_name,
            subject=subject,
            body_html=html_body,
        )
        await email_backend.send(message)
    elif settings.EMAIL_ENABLED:
        email_backend = get_email_backend()
        message = EmailMessage(
            to_email=user.email,
            to_name=user.full_name,
            subject=subject,
            body_html=html_body,
        )
        await email_backend.send(message)

    user.password_reset_token = token
    user.password_reset_sent_at = now
    await db.flush()


class PasswordResetService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def send_admin_password_reset(
        self,
        *,
        actor: User,
        target_user_id: UUID,
        organization_id: Optional[UUID] = None,
    ) -> None:
        result = await self.db.execute(select(User).where(User.id == target_user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        if organization_id is not None:
            mem_svc = OrganizationMembershipService(self.db)
            await mem_svc.assert_can_manage_org(actor, organization_id)
            membership = await mem_svc.get_membership(target_user_id, organization_id)
            if membership is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="User is not a member of this organisation",
                )
            if user.global_role == GlobalRole.SUPER_ADMIN:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot send password reset to a super admin",
                )
        elif actor.global_role != GlobalRole.SUPER_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Super admin access required",
            )

        assert_eligible_for_password_reset(user)

        await send_password_reset_email(
            self.db,
            user,
            accept_language=user.locale,
            require_email_delivery=True,
        )

        audit = AuditService(self.db)
        if organization_id is not None:
            await audit.record_org_action(
                actor_id=actor.id,
                organization_id=organization_id,
                action="password_reset_email",
                entity_type="user",
                entity_id=user.id,
                new_data={"email": user.email},
            )
        else:
            await audit.record_platform_action(
                actor_id=actor.id,
                action="password_reset_email",
                entity_type="user",
                entity_id=user.id,
                new_data={"email": user.email},
            )
        await self.db.commit()