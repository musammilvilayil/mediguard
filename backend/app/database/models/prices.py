"""Prices with their source, and which comparisons were made."""

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base, changed, created, enum_column
from app.database.models.catalogue import DataSource, Medicine


class PriceType(enum.StrEnum):
    """Two different things, which are never compared with each other as if they were one."""

    MRP = "MRP"  # the maximum retail price of one pack of one product
    CEILING_PRICE = "CEILING_PRICE"  # the legal limit for one unit of a formulation


class PriceRecord(Base):
    __tablename__ = "medicine_price_records"
    __table_args__ = (
        Index("ix_medicine_price_records_medicine", "medicine_id", "is_current"),
        Index("ix_medicine_price_records_formulation", "formulation_key", "price_type"),
        CheckConstraint("amount > 0"),
        CheckConstraint("units_per_pack IS NULL OR units_per_pack > 0"),
        CheckConstraint(
            "(price_type = 'MRP' AND medicine_id IS NOT NULL)"
            " OR (price_type = 'CEILING_PRICE' AND formulation_key IS NOT NULL)"
        ),
    )

    price_id: Mapped[int] = mapped_column(primary_key=True)
    price_type: Mapped[PriceType] = mapped_column(enum_column(PriceType, "price_type"))
    medicine_id: Mapped[int | None] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="CASCADE")
    )
    formulation_key: Mapped[str | None] = mapped_column(String(400))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), server_default="INR", default="INR")
    pack_size: Mapped[str | None] = mapped_column(String(50))
    # Tablets in a strip, or doses in an inhaler. Without it there is no price for one unit.
    units_per_pack: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    unit_name: Mapped[str | None] = mapped_column(String(30))
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.source_id"))
    source_url: Mapped[str | None] = mapped_column(String(500))
    source_reference: Mapped[str | None] = mapped_column(String(255))
    # The day or month that the source gives for this price.
    effective_date: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    last_verified: Mapped[date | None] = mapped_column(Date)
    # Older prices stay as history.
    is_current: Mapped[bool] = mapped_column(Boolean, server_default=text("1"), default=True)
    created_at: Mapped[datetime | None] = created()
    updated_at: Mapped[datetime | None] = changed()

    medicine: Mapped[Medicine | None] = relationship()
    source: Mapped[DataSource] = relationship()

    @property
    def unit_price(self) -> Decimal | None:
        if self.price_type is PriceType.CEILING_PRICE:
            return self.amount
        return self.amount / self.units_per_pack if self.units_per_pack else None


class PriceComparison(Base):
    __tablename__ = "price_comparison_history"
    __table_args__ = (Index("ix_price_comparison_history_date", "compared_at"),)

    comparison_id: Mapped[int] = mapped_column(primary_key=True)
    verification_id: Mapped[int] = mapped_column(ForeignKey("verifications.verification_id"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    medicine_id: Mapped[int | None] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="SET NULL")
    )
    products_shown: Mapped[int]
    lowest_unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    highest_unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    compared_at: Mapped[datetime | None] = created()
