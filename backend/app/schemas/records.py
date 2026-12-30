"""The records that admins keep: requests replace the whole record, as on the forms."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, model_validator

from app.models import (
    ApprovalInCountry,
    InformationBasis,
    MarketingStatus,
    OrphanStatus,
    PriceType,
    SupplyStatus,
    SyncStatus,
    TrialStatus,
)
from app.schemas.common import FromRow, Link, Strict, short
from app.schemas.core import UtcDatetime

LongText = Annotated[str, Field(max_length=20_000)]
Country = Annotated[str, Field(pattern=r"^[A-Z]{2}$", description="ISO code, or EU")]


class Sourced(Strict):
    source_id: int
    source_url: Link | None = None
    last_verified: date | None = Field(default=None, description="Empty: today")


class IngredientRequest(Strict):
    name: short(150)


class IngredientRecord(BaseModel):
    ingredient_id: int
    name: str
    medicine_count: int
    has_information: bool


class InformationRequest(Sourced):
    ingredient_name: short(150) | None = None
    medicine_id: int | None = None
    basis: InformationBasis
    jurisdiction: short(80) | None = None
    classification: short(100) | None = None
    uses: LongText | None = None
    mechanism: LongText | None = None
    side_effects: LongText | None = None
    precautions: LongText | None = None
    contraindications: LongText | None = None
    interactions: LongText | None = None
    storage: LongText | None = None
    source_reference: short(255) | None = None
    source_updated: date | None = None

    @model_validator(mode="after")
    def _about_one_thing(self) -> "InformationRequest":
        if (self.ingredient_name is None) == (self.medicine_id is None):
            raise ValueError("Choose an ingredient or a medicine.")
        return self


class InformationRecord(BaseModel):
    information_id: int
    about: str
    ingredient_name: str | None
    medicine_id: int | None
    basis: InformationBasis
    jurisdiction: str | None
    classification: str | None
    uses: str | None
    mechanism: str | None
    side_effects: str | None
    precautions: str | None
    contraindications: str | None
    interactions: str | None
    storage: str | None
    source_id: int
    source_name: str
    source_url: str | None
    source_reference: str | None
    source_updated: date | None
    last_verified: date | None


class PriceRequest(Sourced):
    price_type: PriceType
    medicine_id: int | None = Field(
        default=None, description="For a ceiling price: any medicine of that formulation"
    )
    amount: Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
    pack_size: short(50) | None = None
    units_per_pack: Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=2)] | None = None
    unit_name: short(30) | None = None
    source_reference: short(255) | None = None
    effective_date: date | None = None
    valid_until: date | None = None

    @model_validator(mode="after")
    def _dates_in_order(self) -> "PriceRequest":
        if self.effective_date and self.valid_until and self.valid_until < self.effective_date:
            raise ValueError("The price ends before it begins.")
        return self


class PriceRow(BaseModel):
    price_id: int
    price_type: PriceType
    medicine_id: int | None
    subject: str = Field(description="The medicine, or the formulation of a ceiling price")
    manufacturer: str | None
    amount: Decimal
    pack_size: str | None
    units_per_pack: Decimal | None
    unit_name: str | None
    unit_price: Decimal | None
    source_id: int
    source_name: str
    source_url: str | None
    source_reference: str | None
    effective_date: date | None
    valid_until: date | None
    last_verified: date | None
    is_current: bool
    expired: bool
    is_demo: bool


class CodeRequest(Strict):
    medicine_id: int
    batch_number: short(100) | None = None
    gtin: short(20) | None = None
    serial_number: short(50) | None = None
    code_text: short(500) | None = Field(
        default=None, description="The whole text, for a code that does not follow GS1"
    )
    is_active: bool = True
    note: short(255) | None = None


class CodeRecord(BaseModel):
    qr_id: int
    medicine_id: int
    medicine_name: str
    batch_number: str | None
    gtin: str | None
    serial_number: str | None
    code_text: str | None
    gs1_text: str | None = Field(description="How GS1 writes it, to make a printed code from")
    is_active: bool
    note: str | None
    scan_count: int


class RareRequest(Sourced):
    medicine_name: short(150)
    generic_name: short(150)
    manufacturer: short(150)
    associated_diseases: short(2000) = Field(
        description="Gaucher disease (ORPHA:355); Fabry disease (ORPHA:324)"
    )
    other_brands: short(255) | None = None
    dosage_form: short(50) | None = None
    route: short(50) | None = None
    strength: short(50) | None = None
    therapeutic_category: short(150) | None = None
    atc_code: short(20) | None = None
    official_site: Link | None = None
    is_listed: bool = True


class RareRecord(BaseModel):
    rare_id: int
    medicine_id: int
    medicine_name: str
    generic_name: str | None
    manufacturer: str
    associated_diseases: str
    other_brands: str | None
    dosage_form: str | None
    route: str | None
    strength: str | None
    therapeutic_category: str | None
    atc_code: str | None
    official_site: str | None
    is_listed: bool
    source_id: int
    source_name: str
    source_url: str | None
    last_verified: date | None


class CountryRequest(Strict):
    medicine_id: int
    country_code: Country
    country_name: short(80)
    product_name: short(255) | None = None
    manufacturer: short(150) | None = None
    authorisation_holder: short(150) | None = None
    regulator: short(150) | None = None
    approval_status: ApprovalInCountry
    approval_date: date | None = None
    authorisation_number: short(100) | None = None
    approved_indication: LongText | None = None
    orphan_status: OrphanStatus = OrphanStatus.STATUS_UNKNOWN
    orphan_date: date | None = None
    orphan_designation: short(2000) | None = None
    orphan_url: Link | None = None
    marketing_status: MarketingStatus = MarketingStatus.STATUS_UNKNOWN
    official_url: Link | None = None
    remarks: short(500) | None = None
    source_id: int
    last_verified: date | None = None


class CountryRecord(FromRow):
    status_id: int
    medicine_id: int
    medicine_name: str
    country_code: str
    country_name: str
    product_name: str | None
    manufacturer: str | None
    authorisation_holder: str | None
    regulator: str | None
    approval_status: ApprovalInCountry
    approval_date: date | None
    authorisation_number: str | None
    approved_indication: str | None
    orphan_status: OrphanStatus
    orphan_date: date | None
    orphan_designation: str | None
    orphan_url: str | None
    marketing_status: MarketingStatus
    official_url: str | None
    remarks: str | None
    source_id: int
    source_name: str
    last_verified: date | None


class TrialRequest(Sourced):
    medicine_id: int
    trial_number: short(50)
    title: short(500)
    trial_status: TrialStatus
    phase: short(50) | None = None
    conditions: short(500) | None = None
    sponsor: short(255) | None = None
    countries: short(1000) | None = None
    registry_updated: date | None = None


class TrialRecord(BaseModel):
    trial_id: int
    medicine_id: int
    medicine_name: str
    trial_number: str
    title: str
    trial_status: TrialStatus
    phase: str | None
    conditions: str | None
    sponsor: str | None
    countries: str | None
    registry_updated: date | None
    source_id: int
    source_name: str
    source_url: str | None
    last_verified: date | None


class SupplyRequest(Sourced):
    medicine_id: int
    country_code: Country
    supply_status: SupplyStatus
    distributor: short(255) | None = None
    distribution_notes: short(500) | None = None
    procurement: short(500) | None = None
    patient_support_url: Link | None = None


class SupplyRecord(BaseModel):
    availability_id: int
    medicine_id: int
    medicine_name: str
    country_code: str
    supply_status: SupplyStatus
    distributor: str | None
    distribution_notes: str | None
    procurement: str | None
    patient_support_url: str | None
    source_id: int
    source_name: str
    source_url: str | None
    last_verified: date | None


class SourceRequest(Strict):
    code: Annotated[str, Field(pattern=r"^[A-Z0-9_-]{2,30}$")]
    name: short(150)
    publisher: short(150) | None = None
    url: Link | None = None
    licence: short(150) | None = None
    licence_url: Link | None = None
    usage_note: short(500) | None = None
    is_demo: bool = False


class SourceRecord(FromRow):
    source_id: int
    code: str
    name: str
    publisher: str | None
    url: str | None
    licence: str | None
    licence_url: str | None
    usage_note: str | None
    is_demo: bool
    imported_at: UtcDatetime | None
    last_synced_at: UtcDatetime | None


class ImportOut(BaseModel):
    sync_id: int
    dataset: str
    file_name: str | None
    source_name: str | None
    imported_by: str | None = Field(description="Null for what came with MediGuard")
    status: SyncStatus
    rows_added: int
    rows_updated: int
    rows_rejected: int
    problems: list[str]
    created_at: UtcDatetime


class ImportList(BaseModel):
    total: int
    items: list[ImportOut]


class DatasetOut(BaseModel):
    dataset: str
    title: str
    needed: list[str]
    optional: list[str]
