"""
Organization and User models.

PII fields (email, display_name) are stored as plain strings in Sprint 1.
Field-level encryption via TypeDecorator is added in Sprint 3 (US-054)
without changing the column definitions — only the column type changes.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from packages.db.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Organization(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    # Org-level settings stored as JSON (overrides global defaults)
    # e.g. {"mastery_threshold": 0.7, "auto_approve_content": false}
    settings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    users: Mapped[list["User"]] = relationship(back_populates="org", lazy="select")

    def __repr__(self) -> str:
        return f"<Organization id={self.id} slug={self.slug!r}>"


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    # PII — encrypted at rest in Sprint 3 (US-054)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)

    role: Mapped[str] = mapped_column(
        String(20), nullable=False, default="learner"
    )  # learner | instructor | admin

    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Auth
    hashed_password: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_verification_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # OAuth
    google_sub: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, unique=True)
    microsoft_sub: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, unique=True)

    # Account state
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_active_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # GDPR
    deletion_requested_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    org: Mapped[Optional[Organization]] = relationship(back_populates="users", lazy="select")

    def __repr__(self) -> str:
        return f"<User id={self.id} role={self.role!r}>"
