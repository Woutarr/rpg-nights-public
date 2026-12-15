"""
User domain schemas (DTOs).

Pydantic models for User management.
"""
from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.domain.shared.entity import GlobalRole, OrganizationMembershipRole


class UserBase(BaseModel):
    """Base schema for users."""
    email: EmailStr
    full_name: Optional[str] = Field(None, max_length=255)
    locale: str = Field(default="en", max_length=10)


class UserCreate(UserBase):
    """Schema for creating a user."""
    password: str = Field(..., min_length=8)


class UserRead(UserBase):
    """Schema for reading a user."""
    id: UUID
    global_role: str
    organization_id: Optional[UUID] = None
    is_active: bool
    email_verified: bool = False
    must_change_password: bool = False
    birth_date: Optional[date] = None
    avatar_url: Optional[str] = None
    store_credits: int = 0
    last_login: Optional[datetime] = None
    privacy_accepted_at: Optional[datetime] = None
    email_notifications: bool = True
    discussion_email_default: bool = True
    deletion_requested_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    """Schema for updating a user (self-update)."""
    full_name: Optional[str] = Field(None, max_length=255)
    locale: Optional[str] = Field(None, max_length=10)


class UserOrganizationMembershipItem(BaseModel):
    organization_id: UUID
    role: OrganizationMembershipRole
    can_collect_payments: Optional[bool] = None


class UserOrganizationMembershipRead(BaseModel):
    organization_id: UUID
    organization_name: str
    organization_slug: str
    role: OrganizationMembershipRole
    can_collect_payments: bool = False
    icon_url: Optional[str] = None


class UserOrganizationMembershipsUpdate(BaseModel):
    memberships: List[UserOrganizationMembershipItem] = Field(default_factory=list)


class UserRoleUpdate(BaseModel):
    """Schema for updating a user's global role (Super Admin only)."""
    global_role: GlobalRole


class UserStatusUpdate(BaseModel):
    """Schema for activating/deactivating a user (Super Admin only)."""
    is_active: bool


class UserPreferencesUpdate(BaseModel):
    email_notifications: Optional[bool] = None
    discussion_email_default: Optional[bool] = None


class UserDeletionRequest(BaseModel):
    password: str


class PaginatedUsersResponse(BaseModel):
    items: List[UserRead]
    total: int


class AdminUserOrganizationSummary(BaseModel):
    organization_id: UUID
    organization_name: str
    role: OrganizationMembershipRole


class AdminUserRead(UserRead):
    invited_at: Optional[datetime] = None
    organizations: List[AdminUserOrganizationSummary] = Field(default_factory=list)


class AdminUserInviteCreate(BaseModel):
    email: EmailStr
    full_name: Optional[str] = Field(None, max_length=255)
    locale: str = Field(default="en", max_length=10)
    memberships: List[UserOrganizationMembershipItem] = Field(default_factory=list)


class SuperAdminCreate(BaseModel):
    """SUPER_ADMIN creates another SUPER_ADMIN with an initial password."""
    email: EmailStr
    full_name: Optional[str] = Field(None, max_length=255)
    locale: str = Field(default="en", max_length=10)
    password: str = Field(..., min_length=8, max_length=128)


class PaginatedAdminUsersResponse(BaseModel):
    items: List[AdminUserRead]
    total: int


class UserProfileUpdate(BaseModel):
    """Schema for updating user profile including birth_date."""
    full_name: Optional[str] = Field(None, max_length=255)
    locale: Optional[str] = Field(None, max_length=10)
    birth_date: Optional[date] = None