"""
User API endpoints.

User profile and account settings.
"""
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, EmailStr, Field

from app.core.config import settings
from app.core.database import get_db
from app.core.email import EmailMessage, get_email_backend
from app.core.templates import render_email_change, render_password_changed
from app.domain.user.entity import User
from app.core.security import verify_password, get_password_hash
from app.domain.auth.schemas import (
    MfaAccountConfirmRequest,
    MfaAccountDisableRequest,
    MfaAccountPasswordRequest,
    MfaAccountStatusResponse,
    MfaBackupCodesResponse,
    MfaSetupStartResponse,
)
from app.services.superadmin_mfa_service import MfaError, SuperadminMfaService
from app.domain.user.schemas import (
    UserDeletionRequest,
    UserPreferencesUpdate,
    UserProfileUpdate,
    UserRead,
)
from app.services.user_avatar import UserAvatarService
from app.services.user_serialization import user_to_read
from app.services.gdpr import (
    build_user_data_export,
    record_audit,
    request_account_deletion,
)
from app.api.deps import get_current_active_user
from app.domain.gm_credit.schemas import (
    GmCreditMyOverviewRead,
    GmCreditRedemptionCreate,
    GmCreditRedemptionRead,
    GmCreditRedemptionUpdate,
)
from app.services.gm_credit_service import GmCreditService
from app.core.i18n import (
    parse_stored_locale_from_header,
    resolve_email_locale,
    resolve_ui_locale,
)

router = APIRouter()


# =============================================================================
# User Profile
# =============================================================================

@router.get("/me", response_model=UserRead)
async def get_current_user_profile(
    current_user: User = Depends(get_current_active_user),
):
    """Get current user's profile."""
    return user_to_read(current_user)


@router.post("/me/avatar", response_model=UserRead)
async def upload_my_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    body = await file.read()
    svc = UserAvatarService(db)
    user = await svc.set_avatar(
        current_user, body, file.filename or "avatar"
    )
    await db.commit()
    return user_to_read(user)


@router.delete("/me/avatar", response_model=UserRead)
async def delete_my_avatar(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    user = await UserAvatarService(db).delete_avatar(current_user)
    await db.commit()
    return user_to_read(user)


@router.get(
    "/me/organization-memberships",
    response_model=list,
)
async def get_my_organization_memberships(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    from app.domain.user.schemas import UserOrganizationMembershipRead
    from app.domain.shared.entity import OrganizationMembershipRole
    from app.services.media_urls import icon_url_for_media_id
    from app.services.organization_membership import OrganizationMembershipService

    svc = OrganizationMembershipService(db)
    rows = await svc.list_for_user(current_user.id)
    return [
        UserOrganizationMembershipRead(
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=OrganizationMembershipRole(m.role),
            can_collect_payments=bool(m.can_collect_payments),
            icon_url=icon_url_for_media_id(org.icon_media_id),
        )
        for m, org in rows
    ]


@router.get("/me/gm-credits", response_model=GmCreditMyOverviewRead)
async def get_my_gm_credits(
    organization_id: UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Host balance, history, and redemption requests for one organisation."""
    return await GmCreditService(db).get_my_overview(current_user, organization_id)


@router.get("/me/gm-credits/visible")
async def get_my_gm_credits_nav_visible(
    organization_id: UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Whether the My credits nav link should show for the active organisation."""
    from app.domain.organization.entity import Organization
    from app.domain.shared.entity import GlobalRole
    from app.services.organization_membership import OrganizationMembershipService

    if current_user.global_role == GlobalRole.SUPER_ADMIN:
        return {"visible": False}

    svc = GmCreditService(db)
    membership_svc = OrganizationMembershipService(db)
    if not await membership_svc.can_host_night_for_org(current_user, organization_id):
        return {"visible": False}
    org = await db.get(Organization, organization_id)
    if org is None:
        return {"visible": False}
    if org.gm_credits_enabled:
        return {"visible": True}
    has_activity = await svc.user_has_credit_activity(organization_id, current_user.id)
    return {"visible": has_activity}


@router.post("/me/gm-credits/redemptions", response_model=GmCreditRedemptionRead)
async def create_my_gm_credit_redemption(
    organization_id: UUID = Query(...),
    body: GmCreditRedemptionCreate = ...,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    return await GmCreditService(db).create_redemption(
        current_user, organization_id, body.store_id, body.amount
    )


@router.patch(
    "/me/gm-credits/redemptions/{redemption_id}",
    response_model=GmCreditRedemptionRead,
)
async def update_my_gm_credit_redemption(
    redemption_id: UUID,
    body: GmCreditRedemptionUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    data = body.model_dump(exclude_unset=True)
    return await GmCreditService(db).update_redemption(
        current_user,
        redemption_id,
        data.get("store_id"),
        data.get("amount"),
    )


@router.post(
    "/me/gm-credits/redemptions/{redemption_id}/cancel",
    response_model=GmCreditRedemptionRead,
)
async def cancel_my_gm_credit_redemption(
    redemption_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    return await GmCreditService(db).cancel_redemption(current_user, redemption_id)


@router.put("/me", response_model=UserRead)
async def update_current_user_profile(
    profile_in: UserProfileUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Update current user's profile."""
    update_data = profile_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_user, field, value)

    await db.flush()
    await db.refresh(current_user)

    return user_to_read(current_user)


# =============================================================================
# Password Change
# =============================================================================


class PasswordChangeRequest(BaseModel):
    """Schema for changing password."""
    current_password: str
    new_password: str = Field(..., min_length=8)


@router.put("/me/password")
async def change_password(
    data: PasswordChangeRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    accept_language: Optional[str] = Header(None, alias="Accept-Language"),
):
    """Change current user's password."""
    # Verify current password
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    # Update to new password
    current_user.hashed_password = get_password_hash(data.new_password)
    current_user.must_change_password = False
    await db.flush()

    # Send notification email
    if settings.EMAIL_ENABLED:
        email_locale = resolve_email_locale(
            current_user.locale or parse_stored_locale_from_header(accept_language)
        )
        changed_at = datetime.now(timezone.utc)
        subject, html_body = render_password_changed(
            locale=email_locale,
            changed_at=changed_at,
            user_name=current_user.full_name,
        )

        email_backend = get_email_backend()
        message = EmailMessage(
            to_email=current_user.email,
            to_name=current_user.full_name,
            subject=subject,
            body_html=html_body,
        )
        await email_backend.send(message)

    return {"message": "Password changed successfully"}


# =============================================================================
# Two-factor authentication (optional)
# =============================================================================


@router.get("/me/mfa", response_model=MfaAccountStatusResponse)
async def get_my_mfa_status(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    svc = SuperadminMfaService(db)
    status = await svc.get_status(current_user)
    return MfaAccountStatusResponse(
        enabled=status.enabled,
        unused_backup_codes=status.unused_backup_codes,
        can_disable=status.can_disable,
    )


@router.post("/me/mfa/setup", response_model=MfaSetupStartResponse)
async def start_my_mfa_setup(
    body: MfaAccountPasswordRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    svc = SuperadminMfaService(db)
    try:
        result = await svc.start_setup_for_account(current_user, body.current_password)
        await db.commit()
        return MfaSetupStartResponse(
            provisioning_uri=result.provisioning_uri,
            manual_secret=result.manual_secret,
        )
    except MfaError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)


@router.post("/me/mfa/confirm", response_model=MfaBackupCodesResponse)
async def confirm_my_mfa_setup(
    body: MfaAccountConfirmRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    svc = SuperadminMfaService(db)
    try:
        result = await svc.confirm_setup_for_account(current_user, body.code)
        await db.commit()
        return MfaBackupCodesResponse(backup_codes=result.backup_codes)
    except MfaError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)


@router.post("/me/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
async def disable_my_mfa(
    body: MfaAccountDisableRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    svc = SuperadminMfaService(db)
    try:
        await svc.disable_for_account(
            current_user, body.current_password, body.code
        )
        await db.commit()
    except MfaError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)


@router.post("/me/mfa/backup-codes", response_model=MfaBackupCodesResponse)
async def regenerate_my_mfa_backup_codes(
    body: MfaAccountDisableRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    svc = SuperadminMfaService(db)
    try:
        result = await svc.regenerate_backup_codes_for_account(
            current_user, body.current_password, body.code
        )
        await db.commit()
        return MfaBackupCodesResponse(backup_codes=result.backup_codes)
    except MfaError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)


# =============================================================================
# Email Change
# =============================================================================

# Token expiration: 7 days
EMAIL_CHANGE_TOKEN_EXPIRATION_DAYS = 7


class EmailChangeRequest(BaseModel):
    """Schema for requesting email change."""
    new_email: EmailStr
    password: str = Field(..., description="Current password for verification")


class EmailChangeResponse(BaseModel):
    """Response for email change request."""
    message: str


class EmailChangeConfirmResponse(BaseModel):
    """Response for email change confirmation."""
    success: bool
    message: str


@router.put("/me/email", response_model=EmailChangeResponse)
async def request_email_change(
    data: EmailChangeRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    accept_language: Optional[str] = Header(None, alias="Accept-Language"),
):
    """
    Request to change email address.

    Sends a verification email to the new address.
    The change is not applied until the new email is verified.
    """
    # Verify current password
    if not verify_password(data.password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is incorrect",
        )

    # Check if new email is the same as current
    if data.new_email.lower() == current_user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New email must be different from current email",
        )

    # Check if new email is already in use
    existing_user = await db.execute(
        select(User).where(User.email == data.new_email.lower())
    )
    if existing_user.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email address is already in use",
        )

    # Generate verification token
    token = secrets.token_urlsafe(48)[:64]
    now = datetime.now(timezone.utc)

    # Store pending email change
    current_user.pending_email = data.new_email.lower()
    current_user.pending_email_token = token
    current_user.pending_email_sent_at = now
    await db.flush()

    header_locale = parse_stored_locale_from_header(accept_language)
    email_locale = resolve_email_locale(current_user.locale or header_locale)
    ui_locale = resolve_ui_locale(current_user.locale or header_locale)
    frontend_base_url = settings.FRONTEND_URL
    verification_url = f"{frontend_base_url}/{ui_locale}/auth/verify-email-change?token={token}"

    subject, html_body = render_email_change(
        locale=email_locale,
        verification_url=verification_url,
        user_name=current_user.full_name,
    )

    if settings.EMAIL_ENABLED:
        email_backend = get_email_backend()
        message = EmailMessage(
            to_email=data.new_email,
            to_name=current_user.full_name,
            subject=subject,
            body_html=html_body,
        )
        await email_backend.send(message)

    await db.commit()

    return EmailChangeResponse(
        message="Verification email sent to your new address. Please check your inbox."
    )


@router.get("/me/email/verify", response_model=EmailChangeConfirmResponse)
async def verify_email_change(
    token: str = Query(..., description="Email change verification token"),
    db: AsyncSession = Depends(get_db),
):
    """
    Verify and apply email change.

    Called when user clicks the verification link in the email sent to the new address.
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token is required",
        )

    # Find user by pending email token
    result = await db.execute(
        select(User).where(User.pending_email_token == token)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )

    # Check token expiration
    if user.pending_email_sent_at:
        expiration = user.pending_email_sent_at + timedelta(
            days=EMAIL_CHANGE_TOKEN_EXPIRATION_DAYS
        )
        if datetime.now(timezone.utc) > expiration:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification token has expired",
            )

    # Check that pending email still doesn't exist (race condition)
    existing_user = await db.execute(
        select(User).where(User.email == user.pending_email)
    )
    if existing_user.scalar_one_or_none():
        # Clear pending change
        user.pending_email = None
        user.pending_email_token = None
        user.pending_email_sent_at = None
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email address is now in use by another account",
        )

    # Apply the email change
    user.email = user.pending_email
    user.email_verified = True  # New email is verified by this action
    user.pending_email = None
    user.pending_email_token = None
    user.pending_email_sent_at = None
    await db.commit()

    return EmailChangeConfirmResponse(
        success=True,
        message="Email address changed successfully",
    )


@router.get("/me/data-export")
async def export_my_data(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    payload = await build_user_data_export(db, current_user)
    await record_audit(db, current_user.id, "gdpr.data_export", {})
    await db.commit()
    return payload


@router.patch("/me/preferences", response_model=UserRead)
async def update_my_preferences(
    data: UserPreferencesUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    await db.flush()
    await db.refresh(current_user)
    return user_to_read(current_user)


@router.post("/me/delete-request", response_model=UserRead)
async def request_delete_my_account(
    data: UserDeletionRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(data.password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    user = await request_account_deletion(db, current_user)
    await db.commit()
    await db.refresh(user)
    return user_to_read(user)

