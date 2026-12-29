"""What several areas share."""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.core import UtcDatetime

Link = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^https?://\S+$")
]


def short(length: int) -> type[str]:
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=length)]


class Strict(BaseModel):
    """For requests. Unknown fields are an error, so that a typing mistake is not dropped."""

    model_config = ConfigDict(extra="forbid")


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SourceOut(FromRow):
    """Where a record comes from. Every page that shows a record shows this too."""

    source_id: int
    code: str
    name: str
    publisher: str | None
    url: str | None
    licence: str | None
    licence_url: str | None
    is_demo: bool = Field(description="Invented for trying the application")


class IngredientOut(FromRow):
    name: str
    strength: str | None


class MedicineRef(FromRow):
    """A medicine in a list."""

    medicine_id: int
    medicine_name: str
    brand_name: str | None
    generic_name: str | None
    manufacturer: str
    strength: str | None
    dosage_form: str | None
    is_demo: bool


class MedicineProfile(MedicineRef):
    """Everything that the central record says, without prices."""

    manufacturer_country: str | None = None
    manufacturer_address: str | None = None
    ingredients: list[IngredientOut]
    route: str | None
    release_type: str | None
    therapeutic_category: str | None
    source: SourceOut | None
    source_url: str | None
    source_reference: str | None
    last_verified: date | None
    updated_at: UtcDatetime | None
