"""Super-admin user listing, search, and invite flows."""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.i18n import resolve_email_locale, resolve_ui_locale
from app.core.security import get_password_hash
from app.core.templates import render_superadmin_created, render_user_invite
from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole
from app.domain.user.entity import User
from app.domain.user.schemas import AdminUserInviteCreate, AdminUserRead, SuperAdminCreate
from app.core.email import EmailMessage, get_email_backend
from app.services.audit_service import AuditService
from app.services.organization_membership import OrganizationMembershipService


class AdminUserService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _base_query(
        self,
        *,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        q: Optional[str] = None,
        organization_id: Optional[UUID] = None,
    ):
        base = select(User)
        if role:
            base = base.where(User.global_role == role)
        if is_active is not None:
            base = base.where(User.is_active == is_active)
        if q:
            pattern = f"%{q.strip()}%"
            base = base.where(
                or_(User.email.ilike(pattern), User.full_name.ilike(pattern))
            )
        if organization_id:
            membership_exists = exists(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.user_id == User.id,
                    OrganizationMembership.organization_id == organization_id,
                )
            )
            base = base.where(membership_exists)
        return base

    async def list_users(
        self,
        *,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        q: Optional[str] = None,
        organization_id: Optional[UUID] = None,
        skip: int = 0,
        limit: int = 50,
        sort: str = "name",
    ) -> tuple[list[AdminUserRead], int]:
        base = self._base_query(
            role=role,
            is_active=is_active,
            q=q,
            organization_id=organization_id,
        )

        count_q = select(func.count()).select_from(base.subquery())
        total = (await self.db.execute(count_q)).scalar() or 0

        order = User.email.asc()
        if sort == "-name":
            order = User.full_name.desc().nullslast()
        elif sort == "name":
            order = User.full_name.asc().nullslast()
        elif sort == "-email":
            order = User.email.desc()
        elif sort == "email":
            order = User.email.asc()

        query = base.order_by(order).offset(skip).limit(limit)
        result = await self.db.execute(query)
        users = list(result.scalars().all())
        if not users:
            return [], total

        user_ids = [u.id for u in users]
        memberships_q = await self.db.execute(
            select(OrganizationMembership, Organization)
            .join(Organization, Organization.id == OrganizationMembership.organization_id)
            .where(OrganizationMembership.user_id.in_(user_ids))
        )
        by_user: dict[UUID, list] = {uid: [] for uid in user_ids}
        for membership, org in memberships_q.all():
            by_user[membership.user_id].append(
                {
                    "organization_id": org.id,
                    "organization_name": org.name,
                    "role": membership.role,
                }
            )

        items = [
            AdminUserRead.model_validate(user).model_copy(
                update={"organizations": by_user.get(user.id, [])}
            )
            for user in users
        ]
        return items, total

    async def _send_invite_email(self, user: User, locale: str) -> None:
        token = secrets.token_urlsafe(48)[:64]
        now = datetime.now(timezone.utc)
        user.password_reset_token = token
        user.password_reset_sent_at = now
        user.invited_at = now
        await self.db.flush()

        preferred = user.locale or locale
        email_locale = resolve_email_locale(preferred)
        ui_locale = resolve_ui_locale(preferred)
        invite_url = f"{settings.FRONTEND_URL}/{ui_locale}/auth/accept-invite?token={token}"
        subject, html_body = render_user_invite(
            locale=email_locale,
            invite_url=invite_url,
            user_name=user.full_name,
        )
        if settings.EMAIL_ENABLED:
            email_backend = get_email_backend()
            message = EmailMessage(
                to_email=user.email,
                to_name=user.full_name,
                subject=subject,
                body_html=html_body,
            )
            await email_backend.send(message)

    async def create_super_admin(
        self, data: SuperAdminCreate, actor: User
    ) -> AdminUserRead:
        """Create an activated SUPER_ADMIN with an initial password.

        The new account must change the password on first login. Only
        SUPER_ADMIN callers may reach this (enforced by the route guard).
        """
        email = data.email.lower()
        existing = await self.db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )

        user = User(
            email=email,
            full_name=data.full_name,
            locale=data.locale or "en",
            hashed_password=get_password_hash(data.password),
            global_role=GlobalRole.SUPER_ADMIN,
            is_active=True,
            email_verified=True,
            must_change_password=True,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)

        await AuditService(self.db).record_platform_action(
            actor_id=actor.id,
            action="CREATE",
            entity_type="user",
            entity_id=user.id,
            old_data=None,
            new_data={"global_role": GlobalRole.SUPER_ADMIN.value, "email": email},
        )

        preferred = user.locale or "en"
        email_locale = resolve_email_locale(preferred)
        ui_locale = resolve_ui_locale(preferred)
        login_url = f"{settings.FRONTEND_URL}/{ui_locale}/auth/login"
        subject, html_body = render_superadmin_created(
            locale=email_locale,
            login_url=login_url,
            user_name=user.full_name,
        )
        if settings.EMAIL_ENABLED:
            email_backend = get_email_backend()
            message = EmailMessage(
                to_email=user.email,
                to_name=user.full_name,
                subject=subject,
                body_html=html_body,
            )
            await email_backend.send(message)

        await self.db.commit()
        await self.db.refresh(user)
        return AdminUserRead.model_validate(user).model_copy(update={"organizations": []})

    async def create_invited_user(self, data: AdminUserInviteCreate) -> AdminUserRead:
        email = data.email.lower()
        existing = await self.db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )

        unusable = get_password_hash(secrets.token_urlsafe(32))
        user = User(
            email=email,
            full_name=data.full_name,
            locale=data.locale or "en",
            hashed_password=unusable,
            global_role=GlobalRole.USER,
            is_active=True,
            email_verified=False,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)

        if data.memberships:
            svc = OrganizationMembershipService(self.db)
            items = [
                (m.organization_id, m.role, m.can_collect_payments)
                for m in data.memberships
            ]
            await svc.sync_user_memberships(user.id, items)

        locale = data.locale or "en"
        await self._send_invite_email(user, locale)
        await self.db.commit()
        await self.db.refresh(user)

        rows = await OrganizationMembershipService(self.db).list_for_user(user.id)
        orgs = [
            {
                "organization_id": org.id,
                "organization_name": org.name,
                "role": m.role,
            }
            for m, org in rows
        ]
        return AdminUserRead.model_validate(user).model_copy(update={"organizations": orgs})

    async def invite_to_organization(
        self,
        email: str,
        organization_id: UUID,
        role: OrganizationMembershipRole,
        locale: str = "en",
    ) -> tuple[User, OrganizationMembership]:
        """Create a pending account, email an invite link, and add the org membership.

        Used when an org admin adds someone by email who has no account yet.
        """
        email = email.strip().lower()
        existing = await self.db.execute(select(User).where(func.lower(User.email) == email))
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )

        user = User(
            email=email,
            locale=locale or "en",
            hashed_password=get_password_hash(secrets.token_urlsafe(32)),
            global_role=GlobalRole.USER,
            is_active=True,
            email_verified=False,
        )
        self.db.add(user)
        await self.db.flush()
        # Send before the membership commit so a failed send leaves nothing behind.
        await self._send_invite_email(user, locale or "en")
        membership = await OrganizationMembershipService(self.db).add_member(
            organization_id, user, role
        )
        await self.db.refresh(user)
        return user, membership

    async def resend_invite(self, user_id: UUID) -> None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        if user.email_verified or user.last_login is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User has already accepted the invitation",
            )
        locale = user.locale or "en"
        await self._send_invite_email(user, locale)
        await self.db.commit()