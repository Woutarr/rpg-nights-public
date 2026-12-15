"""
User domain entities.

Contains: User
"""
from datetime import date, datetime
from typing import List, Optional, TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy import false as sa_false
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.shared.entity import Base, TimestampMixin, GlobalRole

if TYPE_CHECKING:
    from app.domain.organization.entity import Organization
    from app.domain.media.entity import Media


class User(Base, TimestampMixin):
    """Application user."""
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    global_role: Mapped[GlobalRole] = mapped_column(
        String(20), default=GlobalRole.USER
    )
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )

    locale: Mapped[str] = mapped_column(String(10), default="en")
    birth_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    avatar_media_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    store_credits: Mapped[int] = mapped_column(Integer, default=0)

    privacy_accepted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa_false()
    )
    email_verification_token: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    email_verification_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    pending_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    pending_email_token: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    pending_email_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    password_reset_token: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    password_reset_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    invited_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    last_login: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True)
    discussion_email_default: Mapped[bool] = mapped_column(Boolean, default=True)
    deletion_requested_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    totp_secret_encrypted: Mapped[Optional[str]] = mapped_column(
        String(512), nullable=True
    )
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)

    organization: Mapped[Optional["Organization"]] = relationship(
        foreign_keys=[organization_id]
    )
    media: Mapped[List["Media"]] = relationship(
        back_populates="uploaded_by_user", cascade="all, delete-orphan"
    )

    def get_age(self) -> Optional[int]:
        """Calculate age from birth_date."""
        if not self.birth_date:
            return None
        today = date.today()
        age = today.year - self.birth_date.year
        if (today.month, today.day) < (self.birth_date.month, self.birth_date.day):
            age -= 1
        return age