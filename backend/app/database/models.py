"""The six MediGuard tables. database/schema.sql is the same schema as plain SQL."""

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Role(enum.StrEnum):
    CONSUMER = "CONSUMER"
    PHARMACIST = "PHARMACIST"
    HEALTHCARE_PROFESSIONAL = "HEALTHCARE_PROFESSIONAL"
    ADMIN = "ADMIN"


class VerificationStatus(enum.StrEnum):
    APPEARS_GENUINE = "APPEARS_GENUINE"
    SUSPICIOUS = "SUSPICIOUS"
    UNABLE_TO_VERIFY = "UNABLE_TO_VERIFY"


class ReviewStatus(enum.StrEnum):
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


def _enum(python_enum: type[enum.Enum], name: str) -> Enum:
    """ENUM on MySQL; VARCHAR plus a CHECK on SQLite, so tests reject bad values too."""
    return Enum(python_enum, name=name, create_constraint=True)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(_enum(Role, "user_role"))
    phone: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, server_default=func.current_timestamp()
    )


class Medicine(Base):
    __tablename__ = "medicines"
    __table_args__ = (Index("ix_medicines_medicine_name", "medicine_name"),)

    medicine_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_name: Mapped[str] = mapped_column(String(150))
    generic_name: Mapped[str | None] = mapped_column(String(150))
    manufacturer: Mapped[str] = mapped_column(String(150))
    dosage_form: Mapped[str | None] = mapped_column(String(50))
    strength: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, server_default=func.current_timestamp()
    )

    batches: Mapped[list["MedicineBatch"]] = relationship(back_populates="medicine")


class MedicineBatch(Base):
    __tablename__ = "medicine_batches"
    __table_args__ = (
        UniqueConstraint("medicine_id", "batch_number"),
        CheckConstraint(
            "manufacturing_date IS NULL OR expiry_date IS NULL OR expiry_date >= manufacturing_date"
        ),
        Index("ix_medicine_batches_batch_number", "batch_number"),
    )

    batch_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.medicine_id"))
    batch_number: Mapped[str] = mapped_column(String(100))
    manufacturing_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    reference_code: Mapped[str | None] = mapped_column(String(150))
    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, server_default=func.current_timestamp()
    )

    medicine: Mapped[Medicine] = relationship(back_populates="batches")


class Verification(Base):
    __tablename__ = "verifications"
    __table_args__ = (
        Index("ix_verifications_user_date", "user_id", "verification_date"),
        Index("ix_verifications_status_date", "verification_status", "verification_date"),
    )

    verification_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("medicine_batches.batch_id"))
    image_path: Mapped[str] = mapped_column(String(255))
    verification_status: Mapped[VerificationStatus] = mapped_column(
        _enum(VerificationStatus, "verification_status")
    )
    verification_date: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, server_default=func.current_timestamp()
    )

    details: Mapped["VerificationDetail"] = relationship(back_populates="verification")


class VerificationDetail(Base):
    __tablename__ = "verification_details"

    detail_id: Mapped[int] = mapped_column(primary_key=True)
    verification_id: Mapped[int] = mapped_column(
        ForeignKey("verifications.verification_id"), unique=True
    )
    ocr_medicine_name: Mapped[str | None] = mapped_column(String(150))
    ocr_batch_number: Mapped[str | None] = mapped_column(String(100))
    ocr_manufacturing_date: Mapped[date | None] = mapped_column(Date)
    ocr_expiry_date: Mapped[date | None] = mapped_column(Date)
    yolo_detected: Mapped[bool] = mapped_column(Boolean)
    cnn_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    database_match: Mapped[bool | None] = mapped_column(Boolean)
    # JSON text: quality metrics, step outcomes and the explanation shown to the user.
    ai_analysis: Mapped[str | None] = mapped_column(Text)

    verification: Mapped[Verification] = relationship(back_populates="details")


class FlaggedReport(Base):
    __tablename__ = "flagged_reports"
    __table_args__ = (Index("ix_flagged_reports_status_date", "review_status", "reported_at"),)

    report_id: Mapped[int] = mapped_column(primary_key=True)
    verification_id: Mapped[int] = mapped_column(ForeignKey("verifications.verification_id"))
    reported_by: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    report_reason: Mapped[str] = mapped_column(Text)
    review_status: Mapped[ReviewStatus] = mapped_column(
        _enum(ReviewStatus, "review_status"), server_default=ReviewStatus.PENDING.value
    )
    admin_remarks: Mapped[str | None] = mapped_column(Text)
    reported_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, server_default=func.current_timestamp()
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
