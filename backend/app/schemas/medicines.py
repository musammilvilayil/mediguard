"""The search, medicine pages and the rare-disease section."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.models import (
    ApprovalInCountry,
    InformationBasis,
    MarketingStatus,
    OrphanStatus,
    SupplyStatus,
    TrialStatus,
)
from app.schemas.common import FromRow, MedicineProfile, MedicineRef, SourceOut


class Suggestion(BaseModel):
    text: str
    kind: Literal["medicine", "brand", "generic", "ingredient"]


class SearchHit(MedicineRef):
    therapeutic_category: str | None
    source_name: str | None
    is_rare: bool
    has_information: bool
    matched: Literal["medicine", "brand", "generic", "ingredient"] | None = Field(
        description="Which name the search words were found in"
    )


class SearchResult(BaseModel):
    total: int
    items: list[SearchHit]


class InformationOut(BaseModel):
    """What one source says. The basis tells an approved label from general information."""

    information_id: int
    about: str = Field(description="The ingredient or medicine that the text is about")
    basis: InformationBasis
    jurisdiction: str | None
    classification: str | None
    uses: str | None
    mechanism: str | None
    side_effects: str | None
    precautions: str | None
    contraindications: str | None
    interactions: list[str]
    storage: str | None
    source: SourceOut
    source_url: str | None
    source_reference: str | None
    source_updated: date | None
    last_verified: date | None


class PackageSize(BaseModel):
    pack_size: str
    source_name: str


class MedicinePage(MedicineProfile):
    information: list[InformationOut]
    package_sizes: list[PackageSize]
    other_strengths: list[MedicineRef] = Field(description="Same ingredients, other strength")
    same_formulation: int = Field(description="How many other products are the same formulation")
    is_rare: bool


# --- Rare-disease medicines ------------------------------------------------------------


class CountryStatusOut(FromRow):
    """Approval, orphan designation and marketing are separate facts."""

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
    source: SourceOut
    last_verified: date | None


class SupplyOut(FromRow):
    """Distribution, which says nothing about the stock of a pharmacy."""

    country_code: str
    supply_status: SupplyStatus
    distributor: str | None
    distribution_notes: str | None
    procurement: str | None
    patient_support_url: str | None
    source: SourceOut
    source_url: str | None
    last_verified: date | None


class TrialOut(FromRow):
    """A trial says nothing about approval, sale or stock."""

    trial_number: str
    title: str
    trial_status: TrialStatus
    phase: str | None
    conditions: str | None
    sponsor: str | None
    countries: str | None
    registry_updated: date | None
    source: SourceOut
    source_url: str | None
    last_verified: date | None


class Disease(BaseModel):
    name: str
    orpha: str | None = Field(description="Its number at Orphanet")


class RareHit(MedicineRef):
    therapeutic_category: str | None
    other_brands: str | None
    diseases: list[Disease]
    approvals: dict[str, ApprovalInCountry] = Field(description="By country code")
    last_verified: date | None


class RareResult(BaseModel):
    total: int
    items: list[RareHit]


class CountryName(BaseModel):
    code: str
    name: str


class RareFilters(BaseModel):
    manufacturers: list[str]
    countries: list[CountryName]


class RarePage(MedicineProfile):
    other_brands: str | None
    atc_code: str | None
    official_site: str | None
    trials: list[TrialOut]
    diseases: list[Disease]
    diseases_source: SourceOut
    diseases_source_url: str | None
    india: CountryStatusOut | None
    india_supply: SupplyOut | None
    international: list[CountryStatusOut]
    international_supply: list[SupplyOut]
    information: list[InformationOut]
