"""
Authentication schemas (DTOs).

Pydantic models for login, registration, and tokens.
"""
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    """Schema for login request."""
    email: EmailStr
    password: str = Field(..., min_length=1)
    remember_me: bool = Field(default=False, description="Keep user logged in for longer")


class RegisterRequest(BaseModel):
    """Schema for user registration."""
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(None, max_length=255)
    organization_slug: str = Field(
        ...,
        min_length=1,
        max_length=100,
        pattern=r"^[a-z0-9-]+$",
        description="Organisation slug from invite link",
    )
    accept_privacy_policy: bool = Field(
        ...,
        description="User must accept the privacy policy to register"
    )


class Token(BaseModel):
    """Schema for JWT token response."""
    access_token: str
    token_type: str = "bearer"


class LoginResponse(BaseModel):
    """Login may return an access token or an MFA challenge for SUPER_ADMIN."""
    access_token: str | None = None
    token_type: str = "bearer"
    mfa_required: bool = False
    mfa_token: str | None = None
    totp_enrolled: bool | None = None


class MfaTokenRequest(BaseModel):
    mfa_token: str = Field(..., min_length=1)


class MfaSetupConfirmRequest(BaseModel):
    mfa_token: str = Field(..., min_length=1)
    code: str = Field(..., min_length=1)


class MfaVerifyRequest(BaseModel):
    mfa_token: str = Field(..., min_length=1)
    code: str = Field(..., min_length=1)


class MfaSetupStartResponse(BaseModel):
    provisioning_uri: str
    manual_secret: str


class MfaVerifyResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    backup_codes: list[str] | None = None


class MfaAccountStatusResponse(BaseModel):
    enabled: bool
    unused_backup_codes: int
    can_disable: bool


class MfaAccountPasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)


class MfaAccountConfirmRequest(BaseModel):
    code: str = Field(..., min_length=1)


class MfaAccountDisableRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    code: str = Field(..., min_length=1)


class MfaBackupCodesResponse(BaseModel):
    backup_codes: list[str]


class TokenPayload(BaseModel):
    """Schema for decoded JWT payload."""
    sub: str  # User ID