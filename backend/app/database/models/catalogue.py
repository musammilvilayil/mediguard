"""The central medicine database: medicines, what is in them, where each fact comes from.

The search, the QR scanner, the check, the prices and the rare-disease section all read these.
"""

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
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base, changed, created, enum_column


class DataSource(Base):
    """Where records come from, and under which terms they may be used."""

    __tablename__ = "data_sources"

    source_id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    publisher: Mapped[str | None] = mapped_column(String(150))
    url: Mapped[str | None] = mapped_column(String(500))
    licence: Mapped[str | None] = mapped_column(String(150))
    licence_url: Mapped[str | None] = mapped_column(String(500))
    usage_note: Mapped[str | None] = mapped_column(String(500))
    # Invented records for trying the application. The website says so wherever it shows them.
    is_demo: Mapped[bool] = mapped_column(Boolean, server_default=text("0"), default=False)
    imported_at: Mapped[datetime | None] = created()
    last_synced_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)


class SyncStatus(enum.StrEnum):
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class DataSyncLog(Base):
    """One import of a file."""

    __tablename__ = "data_sync_logs"
    __table_args__ = (Index("ix_data_sync_logs_created_at", "created_at"),)

    sync_id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.source_id"))
    dataset: Mapped[str] = mapped_column(String(50))
    file_name: Mapped[str | None] = mapped_column(String(255))
    imported_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    status: Mapped[SyncStatus] = mapped_column(enum_column(SyncStatus, "sync_status"))
    rows_added: Mapped[int] = mapped_column(server_default=text("0"), default=0)
    rows_updated: Mapped[int] = mapped_column(server_default=text("0"), default=0)
    rows_rejected: Mapped[int] = mapped_column(server_default=text("0"), default=0)
    # ["Row 7: the price is not a number."]
    problems: Mapped[list | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime | None] = created()


class Manufacturer(Base):
    __tablename__ = "manufacturers"
    __table_args__ = (CheckConstraint("name <> ''"),)

    manufacturer_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    country: Mapped[str | None] = mapped_column(String(80))
    address: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime | None] = created()


class Medicine(Base):
    __tablename__ = "medicines"
    __table_args__ = (
        Index("ix_medicines_medicine_name", "medicine_name"),
        Index("ix_medicines_generic_name", "generic_name"),
        Index("ix_medicines_brand_name", "brand_name"),
        Index("ix_medicines_formulation_key", "formulation_key"),
    )

    medicine_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_name: Mapped[str] = mapped_column(String(150))
    brand_name: Mapped[str | None] = mapped_column(String(150))
    generic_name: Mapped[str | None] = mapped_column(String(150))
    manufacturer_id: Mapped[int] = mapped_column(
        ForeignKey("manufacturers.manufacturer_id", ondelete="RESTRICT")
    )
    dosage_form: Mapped[str | None] = mapped_column(String(50))
    strength: Mapped[str | None] = mapped_column(String(50))
    route: Mapped[str | None] = mapped_column(String(50))
    release_type: Mapped[str | None] = mapped_column(String(50))
    therapeutic_category: Mapped[str | None] = mapped_column(String(150))
    # Equal for medicines with the same ingredients, strengths, form, route and release type.
    # Empty as long as one of them is not known: such a medicine is never called the same as
    # another. Set by services/formulation.py.
    formulation_key: Mapped[str | None] = mapped_column(String(400))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.source_id"))
    source_url: Mapped[str | None] = mapped_column(String(500))
    source_reference: Mapped[str | None] = mapped_column(String(255))
    last_verified: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime | None] = created()
    updated_at: Mapped[datetime | None] = changed()

    batches: Mapped[list["MedicineBatch"]] = relationship(back_populates="medicine")
    maker: Mapped[Manufacturer] = relationship()
    source: Mapped[DataSource | None] = relationship()
    ingredients: Mapped[list["MedicineIngredient"]] = relationship(
        order_by="MedicineIngredient.position",
        cascade="all, delete-orphan",
        passive_deletes=True,
        back_populates="medicine",
    )

    @property
    def manufacturer(self) -> str:
        return self.maker.name

    @property
    def is_demo(self) -> bool:
        return self.source is not None and self.source.is_demo


class ActiveIngredient(Base):
    __tablename__ = "active_ingredients"
    __table_args__ = (CheckConstraint("name <> ''"),)

    ingredient_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    created_at: Mapped[datetime | None] = created()


class MedicineIngredient(Base):
    __tablename__ = "medicine_ingredients"
    __table_args__ = (Index("ix_medicine_ingredients_ingredient", "ingredient_id"),)

    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="CASCADE"), primary_key=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("active_ingredients.ingredient_id"), primary_key=True
    )
    strength: Mapped[str | None] = mapped_column(String(50))
    position: Mapped[int] = mapped_column(server_default=text("0"), default=0)

    medicine: Mapped[Medicine] = relationship(back_populates="ingredients")
    ingredient: Mapped[ActiveIngredient] = relationship()

    @property
    def name(self) -> str:
        return self.ingredient.name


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
    created_at: Mapped[datetime | None] = created()

    medicine: Mapped[Medicine] = relationship(back_populates="batches")


class InformationBasis(enum.StrEnum):
    APPROVED_LABEL = "APPROVED_LABEL"  # what a regulator approved, for one country
    EDUCATIONAL = "EDUCATIONAL"  # general information, not an approved use


class MedicineInformation(Base):
    """What a source says about a medicine, or about every medicine with one ingredient."""

    __tablename__ = "medicine_information"
    __table_args__ = (
        Index("ix_medicine_information_medicine", "medicine_id"),
        Index("ix_medicine_information_ingredient", "ingredient_id"),
        CheckConstraint("(medicine_id IS NULL) <> (ingredient_id IS NULL)"),
    )

    information_id: Mapped[int] = mapped_column(primary_key=True)
    medicine_id: Mapped[int | None] = mapped_column(
        ForeignKey("medicines.medicine_id", ondelete="CASCADE")
    )
    ingredient_id: Mapped[int | None] = mapped_column(
        ForeignKey("active_ingredients.ingredient_id", ondelete="CASCADE")
    )
    basis: Mapped[InformationBasis] = mapped_column(
        enum_column(InformationBasis, "information_basis")
    )
    jurisdiction: Mapped[str | None] = mapped_column(String(80))
    classification: Mapped[str | None] = mapped_column(String(100))
    uses: Mapped[str | None] = mapped_column(Text)
    mechanism: Mapped[str | None] = mapped_column(Text)
    side_effects: Mapped[str | None] = mapped_column(Text)
    precautions: Mapped[str | None] = mapped_column(Text)
    contraindications: Mapped[str | None] = mapped_column(Text)
    storage: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.source_id"))
    source_url: Mapped[str | None] = mapped_column(String(500))
    source_reference: Mapped[str | None] = mapped_column(String(255))
    # When the source last changed its text, and when somebody last compared ours with it.
    source_updated: Mapped[date | None] = mapped_column(Date)
    last_verified: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime | None] = changed()

    source: Mapped[DataSource] = relationship()
    ingredient: Mapped[ActiveIngredient | None] = relationship()
    medicine: Mapped[Medicine | None] = relationship()
    interactions: Mapped[list["MedicineInteraction"]] = relationship(
        order_by="MedicineInteraction.interaction_id",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class MedicineInteraction(Base):
    """One interaction, with the source of the information it belongs to."""

    __tablename__ = "medicine_interactions"
    __table_args__ = (Index("ix_medicine_interactions_information", "information_id"),)

    interaction_id: Mapped[int] = mapped_column(primary_key=True)
    information_id: Mapped[int] = mapped_column(
        ForeignKey("medicine_information.information_id", ondelete="CASCADE")
    )
    # Empty when the source describes several in one text.
    interacts_with: Mapped[str | None] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
