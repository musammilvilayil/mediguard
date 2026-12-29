"""Medicines for rare diseases. Approval, orphan designation, marketing and supply are separate
columns, because none of them follows from another. Stock in a pharmacy has no column: there is no
live source for it.
"""

import enum
from datetime import date, datetime

from sqlalchemy import Boolean, Date, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base, changed, created, enum_column
from app.database.models.catalogue import DataSource, Medicine


class ApprovalInCountry(enum.StrEnum):
    APPROVED_IN_COUNTRY = "APPROVED_IN_COUNTRY"
    INVESTIGATIONAL = "INVESTIGATIONAL"
    NOT_APPROVED_IN_SOURCE = "NOT_APPROVED_IN_SOURCE"
    STATUS_UNKNOWN = "STATUS_UNKNOWN"


class OrphanStatus(enum.StrEnum):
    ORPHAN_DESIGNATED = "ORPHAN_DESIGNATED"
    STATUS_UNKNOWN = "STATUS_UNKNOWN"


class MarketingStatus(enum.StrEnum):
    MARKETED = "MARKETED"
    DISCONTINUED = "DISCONTINUED"
    STATUS_UNKNOWN = "STATUS_UNKNOWN"


class SupplyStatus(enum.StrEnum):
    SUPPLY_CONFIRMED = "SUPPLY_CONFIRMED"
    SUPPLY_NOT_CONFIRMED = "SUPPLY_NOT_CONFIRMED"
    STATUS_UNKNOWN = "STATUS_UNKNOWN"


class RareMedicine(Base):
    """What the central record of a medicine does not say: the rare diseases it is linked with."""

    __tablename__ = "rare_disease_medicines"

    rare_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="CASCADE"), unique=True
    )
    # "Gaucher disease (ORPHA:355); Fabry disease (ORPHA:324)"
    associated_diseases: Mapped[str] = mapped_column(Text)
    other_brands: Mapped[str | None] = mapped_column(String(255))
    atc_code: Mapped[str | None] = mapped_column(String(20))
    is_listed: Mapped[bool] = mapped_column(Boolean, server_default=text("1"), default=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.source_id"))
    source_url: Mapped[str | None] = mapped_column(String(500))
    last_verified: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime | None] = created()
    updated_at: Mapped[datetime | None] = changed()

    medicine: Mapped[Medicine] = relationship()
    source: Mapped[DataSource] = relationship()


class CountryStatus(Base):
    __tablename__ = "medicine_country_status"
    __table_args__ = (
        UniqueConstraint("medicine_id", "country_code"),
        Index("ix_medicine_country_status_country", "country_code", "approval_status"),
    )

    status_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="CASCADE")
    )
    country_code: Mapped[str] = mapped_column(String(2))  # ISO 3166, and EU
    country_name: Mapped[str] = mapped_column(String(80))
    product_name: Mapped[str | None] = mapped_column(String(255))
    manufacturer: Mapped[str | None] = mapped_column(String(150))
    authorisation_holder: Mapped[str | None] = mapped_column(String(150))
    regulator: Mapped[str | None] = mapped_column(String(150))
    approval_status: Mapped[ApprovalInCountry] = mapped_column(
        enum_column(ApprovalInCountry, "country_approval"),
        server_default=ApprovalInCountry.STATUS_UNKNOWN.value,
    )
    approval_date: Mapped[date | None] = mapped_column(Date)
    authorisation_number: Mapped[str | None] = mapped_column(String(100))
    approved_indication: Mapped[str | None] = mapped_column(Text)
    orphan_status: Mapped[OrphanStatus] = mapped_column(
        enum_column(OrphanStatus, "orphan_status"),
        server_default=OrphanStatus.STATUS_UNKNOWN.value,
    )
    orphan_date: Mapped[date | None] = mapped_column(Date)
    orphan_designation: Mapped[str | None] = mapped_column(Text)
    orphan_url: Mapped[str | None] = mapped_column(String(500))
    marketing_status: Mapped[MarketingStatus] = mapped_column(
        enum_column(MarketingStatus, "marketing_status"),
        server_default=MarketingStatus.STATUS_UNKNOWN.value,
    )
    official_url: Mapped[str | None] = mapped_column(String(500))
    remarks: Mapped[str | None] = mapped_column(String(500))
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.source_id"))
    last_verified: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime | None] = changed()

    source: Mapped[DataSource] = relationship()


class AvailabilityRecord(Base):
    """Distribution in a country, and how patients can ask for the medicine."""

    __tablename__ = "medicine_availability_records"
    __table_args__ = (UniqueConstraint("medicine_id", "country_code"),)

    availability_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="CASCADE")
    )
    country_code: Mapped[str] = mapped_column(String(2))
    supply_status: Mapped[SupplyStatus] = mapped_column(
        enum_column(SupplyStatus, "supply_status"),
        server_default=SupplyStatus.STATUS_UNKNOWN.value,
    )
    distributor: Mapped[str | None] = mapped_column(String(255))
    distribution_notes: Mapped[str | None] = mapped_column(String(500))
    procurement: Mapped[str | None] = mapped_column(String(500))
    patient_support_url: Mapped[str | None] = mapped_column(String(500))
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.source_id"))
    source_url: Mapped[str | None] = mapped_column(String(500))
    last_verified: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime | None] = changed()

    source: Mapped[DataSource] = relationship()
