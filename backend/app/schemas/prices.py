from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import FromRow, IngredientOut, SourceOut


class PriceOut(BaseModel):
    """The maximum retail price of one pack, with where and when it was recorded."""

    mrp: Decimal
    currency: str
    pack_size: str | None
    unit_name: str | None
    unit_price: Decimal | None = Field(description="MRP divided by the units in the pack")
    source: SourceOut
    source_url: str | None
    source_reference: str | None
    effective_date: date | None = Field(description="The day or month the source gives")
    last_verified: date | None


class ComparedProduct(BaseModel):
    medicine_id: int | None = Field(description="Null when the scanned product is not in the list")
    medicine_name: str
    generic_name: str | None
    composition: list[IngredientOut]
    manufacturer: str | None
    dosage_form: str | None
    is_scanned: bool = Field(description="The product that the others are compared with")
    is_demo: bool
    price: PriceOut | None = Field(description="Null when no price is recorded")


class SuggestedProduct(ComparedProduct):
    """One of the two lowest prices among the others. The price is the only reason."""

    saving_per_unit: Decimal | None = Field(
        description="Below zero when it costs more. Null when the own price is not known"
    )


class CeilingOut(FromRow):
    """The legal limit for one unit of the formulation. Not a market price."""

    amount: Decimal
    unit_name: str | None
    source: SourceOut
    source_url: str | None
    effective_date: date | None


class FormulationOut(BaseModel):
    ingredients: list[IngredientOut]
    dosage_form: str
    route: str
    release_type: str


class PriceComparisonOut(BaseModel):
    verification_id: int | None = Field(description="Null for a medicine from the search")
    status: Literal["compared", "not_identified", "formulation_unknown", "no_prices"]
    explanation: str | None = Field(description="Why there is no comparison, if there is none")
    medicine_name: str | None
    formulation: FormulationOut | None
    products: list[ComparedProduct] = Field(description="The scanned one first, then by unit price")
    suggestions: list[SuggestedProduct] = Field(description="The two lowest prices of others")
    more: int = Field(description="Matching products that are not shown")
    lowest_unit_price: Decimal | None
    highest_unit_price: Decimal | None
    savings_per_pack: Decimal | None = Field(
        description="For a pack like the scanned one, at the lowest unit price"
    )
    ceiling: CeilingOut | None
    notes: list[str]
