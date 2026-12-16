"""
Organization domain schemas (DTOs).
"""
from datetime import datetime
from typing import Optional, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.domain.organization.reserved_slugs import RESERVED_ORGANIZATION_SLUGS
from app.domain.shared.entity import OrganizationMembershipRole


class OrganizationBase(BaseModel):
    """Base schema with common fields."""
    name: str = Field(..., min_length=1, max_length=255)
    legal_registration_number: Optional[str] = Field(None, max_length=100)
    contact_email: Optional[EmailStr] = None
    timezone: str = Field(default="Europe/Amsterdam", max_length=64)


class OrganizationCreate(OrganizationBase):
    """Schema for creating a new organization."""
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")

    @field_validator("slug")
    @classmethod
    def slug_not_reserved(cls, value: str) -> str:
        if value in RESERVED_ORGANIZATION_SLUGS:
            raise ValueError(f"Slug '{value}' is reserved and cannot be used")
        return value


class OrganizationUpdate(BaseModel):
    """Schema for updating an organization (all fields optional)."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    legal_registration_number: Optional[str] = Field(None, max_length=100)
    contact_email: Optional[EmailStr] = None
    is_public: Optional[bool] = None
    timezone: Optional[str] = Field(None, max_length=64)


class OrganizationPublicUpdate(BaseModel):
    """Org admin may only toggle public visibility."""
    is_public: bool


class OrganizationTimezoneUpdate(BaseModel):
    """Org admin may set the organisation event timezone."""
    timezone: str = Field(..., min_length=1, max_length=64)


class OrganizationWaitlistUpdate(BaseModel):
    """Org admin sets maximum waitlist spots per full table."""
    max_waitlist: int = Field(..., ge=0, le=99)


class OrganizationProfileUpdate(BaseModel):
    """Org admin may change the public display name; slug is derived server-side."""
    name: str = Field(..., min_length=1, max_length=255)


class OrganizationGmCreditSettingsUpdate(BaseModel):
    """Org admin configures GM credit amount per completed session."""
    gm_credit_per_session: int = Field(..., ge=0, le=100)


class OrganizationRead(OrganizationBase):
    """Schema for reading an organization."""
    id: UUID
    slug: str
    is_public: bool = False
    gm_credits_enabled: bool = True
    gm_credit_per_session: int = 1
    max_waitlist: int = 99
    icon_url: Optional[str] = None
    archived_at: Optional[datetime] = None
    purge_available_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OrganizationPublicRead(BaseModel):
    """Public club-night organiser listing."""
    id: UUID
    name: str
    slug: str

    model_config = ConfigDict(from_attributes=True)


class OrganizationBySlugRead(BaseModel):
    """Organisation resolved from invite / org URL slug."""
    id: UUID
    name: str
    slug: str
    is_public: bool
    timezone: str
    icon_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class JoinOrganizationResponse(BaseModel):
    """Result of joining an organisation via invite link."""
    organization_id: UUID
    membership_id: UUID
    role: OrganizationMembershipRole
    already_member: bool = False


class OrganizationMemberCreate(BaseModel):
    """Add a user to an organisation by email or user id."""
    email: Optional[EmailStr] = None
    user_id: Optional[UUID] = None
    role: OrganizationMembershipRole

    @model_validator(mode="after")
    def require_identifier(self) -> Self:
        if not self.email and not self.user_id:
            raise ValueError("email or user_id is required")
        return self


class OrganizationMemberRoleUpdate(BaseModel):
    role: OrganizationMembershipRole


class OrganizationMemberUpdate(BaseModel):
    """Patch org membership: role and/or payment collector flag."""

    role: Optional[OrganizationMembershipRole] = None
    can_collect_payments: Optional[bool] = None

    @model_validator(mode="after")
    def require_field(self) -> Self:
        if self.role is None and self.can_collect_payments is None:
            raise ValueError("role or can_collect_payments is required")
        return self


class OrganizationMemberRead(BaseModel):
    user_id: UUID
    organization_id: UUID
    email: str
    full_name: Optional[str] = None
    role: OrganizationMembershipRole
    membership_id: UUID
    can_collect_payments: bool = False
    # Account created by invitation and not yet activated by the user.
    invite_pending: bool = False
    # True only on the add-member response when this request sent an invitation.
    invited: bool = False

    model_config = ConfigDict(from_attributes=True)


class HomePreviewTableRead(BaseModel):
    """Published table teaser for the global homepage (no participant data)."""

    id: UUID
    title: str
    game_system_name: Optional[str] = None
    cover_image_url: Optional[str] = None
    min_age: Optional[int] = None
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    confirmed_count: int = 0
    occurrence_starts_at: datetime
    occurrence_ends_at: datetime
    venue_path: Optional[str] = None
    description_excerpt: Optional[str] = None


class HomePreviewOrgRowRead(BaseModel):
    """One organisation band on the homepage with upcoming table cards."""

    id: UUID
    name: str
    slug: str
    icon_url: Optional[str] = None
    timezone: str
    tables: list[HomePreviewTableRead] = Field(default_factory=list)