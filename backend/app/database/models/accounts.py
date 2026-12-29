"""People, what the application tells them, and the log of what they did."""

import enum
from datetime import datetime

from sqlalchemy import (
    JSON,
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.models.base import Base, created, enum_column


class Role(enum.StrEnum):
    CONSUMER = "CONSUMER"
    HEALTHCARE_PROFESSIONAL = "HEALTHCARE_PROFESSIONAL"
    ADMIN = "ADMIN"


class ApprovalStatus(enum.StrEnum):
    """Only for professionals. An admin looks at a registration before it counts."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(enum_column(Role, "user_role"))
    phone: Mapped[str | None] = mapped_column(String(20))
    # The next three describe a professional. Consumers leave them empty.
    designation: Mapped[str | None] = mapped_column(String(100))
    organisation: Mapped[str | None] = mapped_column(String(150))
    registration_number: Mapped[str | None] = mapped_column(String(60))
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        enum_column(ApprovalStatus, "approval_status"),
        server_default=ApprovalStatus.APPROVED.value,
        default=ApprovalStatus.APPROVED,
    )
    # A switched-off account keeps its history, but nobody can sign in with it.
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("1"), default=True)
    created_at: Mapped[datetime | None] = created()

    @property
    def is_approved(self) -> bool:
        return self.approval_status is ApprovalStatus.APPROVED


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "is_read", "created_at"),)

    notification_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    kind: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(150))
    message: Mapped[str] = mapped_column(String(500))
    # A page of the website, such as /my-reviews/MR-1001.
    link: Mapped[str | None] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, server_default=text("0"), default=False)
    created_at: Mapped[datetime | None] = created()
    read_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)


class AuditEvent(Base):
    """Who did what, and when. Never holds passwords, photos or text read from a package."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_created_at", "created_at"),
        Index("ix_audit_events_type_date", "event_type", "created_at"),
        CheckConstraint("event_type <> ''"),
    )

    event_id: Mapped[int] = mapped_column(primary_key=True)
    # Empty for what the system does by itself, and for people without an account.
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    event_type: Mapped[str] = mapped_column(String(50))
    event_data: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime | None] = created()
