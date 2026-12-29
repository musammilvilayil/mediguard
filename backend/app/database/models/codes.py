"""QR codes and data matrix codes on packages, and what people scanned."""

import enum
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base, changed, created, enum_column
from app.database.models.catalogue import Medicine, MedicineBatch


class MedicineQrCode(Base):
    """A code that belongs to a medicine, to one of its batches, or to one single package."""

    __tablename__ = "medicine_qr_codes"
    __table_args__ = (
        Index("ix_medicine_qr_codes_gtin", "gtin"),
        CheckConstraint("gtin IS NOT NULL OR code_text IS NOT NULL"),
    )

    qr_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="CASCADE")
    )
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("medicine_batches.batch_id", ondelete="CASCADE")
    )
    # The product number of GS1, always with 14 digits.
    gtin: Mapped[str | None] = mapped_column(String(14))
    serial_number: Mapped[str | None] = mapped_column(String(50))
    # For codes that do not follow GS1: the whole text.
    code_text: Mapped[str | None] = mapped_column(String(500))
    # gtin, batch and serial number together, so that no code is registered twice.
    code_key: Mapped[str] = mapped_column(String(255), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("1"), default=True)
    note: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime | None] = created()
    updated_at: Mapped[datetime | None] = changed()

    medicine: Mapped[Medicine] = relationship()
    batch: Mapped[MedicineBatch | None] = relationship()


class ScanStatus(enum.StrEnum):
    """What the code says compared with the records. None of them means "genuine"."""

    VERIFIED_INFORMATION = "VERIFIED_INFORMATION"
    UNREGISTERED_CODE = "UNREGISTERED_CODE"
    INFORMATION_MISMATCH = "INFORMATION_MISMATCH"
    UNABLE_TO_VERIFY = "UNABLE_TO_VERIFY"


class ScanReview(enum.StrEnum):
    NOT_NEEDED = "NOT_NEEDED"
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class QrScan(Base):
    __tablename__ = "qr_scan_history"
    __table_args__ = (
        Index("ix_qr_scan_history_status_date", "scan_status", "scanned_at"),
        Index("ix_qr_scan_history_review", "review_status", "scanned_at"),
        Index("ix_qr_scan_history_user", "user_id", "scanned_at"),
    )

    scan_id: Mapped[int] = mapped_column(primary_key=True)
    # Empty for somebody without an account.
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    qr_id: Mapped[int | None] = mapped_column(
        ForeignKey("medicine_qr_codes.qr_id", ondelete="SET NULL")
    )
    medicine_id: Mapped[int | None] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="SET NULL")
    )
    # Empty when the code is not about a medicine: it can hold a private link or a password.
    content: Mapped[str | None] = mapped_column(String(500))
    content_format: Mapped[str] = mapped_column(String(30))
    gtin: Mapped[str | None] = mapped_column(String(14))
    batch_number: Mapped[str | None] = mapped_column(String(100))
    serial_number: Mapped[str | None] = mapped_column(String(50))
    expiry_date: Mapped[date | None] = mapped_column(Date)
    scan_status: Mapped[ScanStatus] = mapped_column(enum_column(ScanStatus, "scan_status"))
    reasons: Mapped[list | None] = mapped_column(JSON(none_as_null=True))
    review_status: Mapped[ScanReview] = mapped_column(
        enum_column(ScanReview, "scan_review"),
        server_default=ScanReview.NOT_NEEDED.value,
        default=ScanReview.NOT_NEEDED,
    )
    # What a professional wrote about a difference, and what an admin made of it.
    discrepancy_note: Mapped[str | None] = mapped_column(Text)
    reported_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    admin_remarks: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    scanned_at: Mapped[datetime | None] = created()

    code: Mapped[MedicineQrCode | None] = relationship()
    medicine: Mapped[Medicine | None] = relationship()
