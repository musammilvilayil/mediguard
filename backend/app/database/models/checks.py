"""Checks of a package, what was found, and reports about them."""

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.accounts import Role
from app.database.models.base import Base, enum_column
from app.database.models.catalogue import Medicine


class VerificationStatus(enum.StrEnum):
    APPEARS_GENUINE = "APPEARS_GENUINE"
    SUSPICIOUS = "SUSPICIOUS"
    UNABLE_TO_VERIFY = "UNABLE_TO_VERIFY"


class FindingKind(enum.StrEnum):
    ISSUE = "ISSUE"
    EVIDENCE = "EVIDENCE"


class ReviewStatus(enum.StrEnum):
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class Verification(Base):
    __tablename__ = "verifications"
    __table_args__ = (
        Index("ix_verifications_user_date", "user_id", "verification_date"),
        Index("ix_verifications_status_date", "verification_status", "verification_date"),
        CheckConstraint("user_id IS NOT NULL OR actor_role = 'CONSUMER'"),
    )

    verification_id: Mapped[int] = mapped_column(primary_key=True)
    # Empty for somebody who checked a package without an account.
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    # The role at the time of the check. It stays when the account gets another one.
    actor_role: Mapped[Role] = mapped_column(enum_column(Role, "actor_role"))
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("medicine_batches.batch_id"))
    # The medicine whose name was read, for the price comparison. Not a statement that the package
    # is genuine, and not used for the result.
    medicine_id: Mapped[int | None] = mapped_column(ForeignKey("medicines.medicine_id"))
    image_path: Mapped[str] = mapped_column(String(255))
    verification_status: Mapped[VerificationStatus] = mapped_column(
        enum_column(VerificationStatus, "verification_status")
    )
    verification_date: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, server_default=func.current_timestamp()
    )

    details: Mapped["VerificationDetail"] = relationship(back_populates="verification")
    medicine: Mapped[Medicine | None] = relationship()


class VerificationDetail(Base):
    __tablename__ = "verification_details"
    __table_args__ = (
        CheckConstraint("quality_score IS NULL OR quality_score BETWEEN 0 AND 100"),
        CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 100"),
    )

    detail_id: Mapped[int] = mapped_column(primary_key=True)
    verification_id: Mapped[int] = mapped_column(
        ForeignKey("verifications.verification_id"), unique=True
    )
    ocr_medicine_name: Mapped[str | None] = mapped_column(String(150))
    ocr_batch_number: Mapped[str | None] = mapped_column(String(100))
    ocr_manufacturing_date: Mapped[date | None] = mapped_column(Date)
    ocr_expiry_date: Mapped[date | None] = mapped_column(Date)
    ocr_composition: Mapped[str | None] = mapped_column(String(150))
    ocr_manufacturer: Mapped[str | None] = mapped_column(String(150))
    qr_payload: Mapped[str | None] = mapped_column(String(250))
    # {"batch_number": "what the photo said"} for each detail that the person changed.
    fields_edited_by_user: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    quality_score: Mapped[int | None]
    # How much could be read and compared, 0 to 100. Not a chance of being genuine.
    confidence: Mapped[int | None]
    yolo_detected: Mapped[bool] = mapped_column(Boolean)
    cnn_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    database_match: Mapped[bool | None] = mapped_column(Boolean)
    # JSON text: quality metrics, step outcomes and the explanation shown to the user.
    ai_analysis: Mapped[str | None] = mapped_column(Text)
    professional_notes: Mapped[str | None] = mapped_column(Text)
    notes_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    notes_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)

    verification: Mapped[Verification] = relationship(back_populates="details")
    findings: Mapped[list["VerificationFinding"]] = relationship(
        order_by="VerificationFinding.finding_id",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class VerificationFinding(Base):
    """One thing that speaks for or against the package, in words."""

    __tablename__ = "verification_findings"
    __table_args__ = (CheckConstraint("kind IN ('ISSUE','EVIDENCE')"),)

    finding_id: Mapped[int] = mapped_column(primary_key=True)
    detail_id: Mapped[int] = mapped_column(
        ForeignKey("verification_details.detail_id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(10))
    description: Mapped[str] = mapped_column(String(500))


class FlaggedReport(Base):
    __tablename__ = "flagged_reports"
    __table_args__ = (
        Index("ix_flagged_reports_status_date", "review_status", "reported_at"),
        CheckConstraint("reported_by IS NOT NULL OR reporter_role = 'CONSUMER'"),
    )

    report_id: Mapped[int] = mapped_column(primary_key=True)
    verification_id: Mapped[int] = mapped_column(ForeignKey("verifications.verification_id"))
    reported_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    reporter_role: Mapped[Role] = mapped_column(enum_column(Role, "reporter_role"))
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    report_reason: Mapped[str] = mapped_column(Text)
    review_status: Mapped[ReviewStatus] = mapped_column(
        enum_column(ReviewStatus, "review_status"), server_default=ReviewStatus.PENDING.value
    )
    admin_remarks: Mapped[str | None] = mapped_column(Text)
    reported_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, server_default=func.current_timestamp()
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
