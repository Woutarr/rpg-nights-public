"""
Organization domain schemas (DTOs).
"""
from datetime import datetime
from typing import Optional, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.domain.shared.entity import OrganizationMembershipRole


class OrganizationBase(BaseModel):
    """Base schema with common fields."""
    name: str = Field(..., min_length=1, max_length=255)
    legal_registration_number: Optional[str] = Field(None, max_length=100)
    contact_email: Optional[EmailStr] = None


class OrganizationCreate(OrganizationBase):
    """Schema for creating a new organization."""
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")


class OrganizationUpdate(BaseModel):
    """Schema for updating an organization (all fields optional)."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    legal_registration_number: Optional[str] = Field(None, max_length=100)
    contact_email: Optional[EmailStr] = None
    is_public: Optional[bool] = None


class OrganizationPublicUpdate(BaseModel):
    """Org admin may only toggle public visibility."""
    is_public: bool


class OrganizationRead(OrganizationBase):
    """Schema for reading an organization."""
    id: UUID
    slug: str
    is_public: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OrganizationPublicRead(BaseModel):
    """Public club-night organiser listing."""
    id: UUID
    name: str
    slug: str

    model_config = ConfigDict(from_attributes=True)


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


class OrganizationMemberRead(BaseModel):
    user_id: UUID
    organization_id: UUID
    email: str
    full_name: Optional[str] = None
    role: OrganizationMembershipRole
    membership_id: UUID

    model_config = ConfigDict(from_attributes=True)