from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.database.models import ScanReview, ScanStatus
from app.schemas.common import FromRow, MedicineProfile, Strict
from app.schemas.core import UtcDatetime


class ContentRequest(Strict):
    """What the camera scanner on the website read."""

    content: Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class DecodedOut(FromRow):
    content: str
    format: Literal["GS1", "GS1_DIGITAL_LINK", "STRUCTURED_TEXT", "OTHER"]
    gtin: str | None
    batch_number: str | None
    serial_number: str | None
    manufacturing_date: date | None
    expiry_date: date | None
    medicine_name: str | None
    brand_name: str | None
    generic_name: str | None
    manufacturer: str | None
    strength: str | None
    dosage_form: str | None
    licence_number: str | None


class BatchRecord(FromRow):
    batch_number: str
    manufacturing_date: date | None
    expiry_date: date | None


class CodeReference(BaseModel):
    """For professionals and admins: the registered code and batch behind the answer."""

    qr_id: int | None
    code_note: str | None
    registered_batch: str | None
    registered_serial: str | None
    batch_reference: str | None
    earlier_scans: int = Field(description="Scans of the same product number, batch and serial")


class ScanOut(BaseModel):
    scan_id: int
    scan_status: ScanStatus
    reasons: list[str]
    warnings: list[str]
    note: str
    decoded: DecodedOut
    medicine: MedicineProfile | None
    batch: BatchRecord | None
    reference: CodeReference | None = None
    can_report: bool


class DiscrepancyRequest(Strict):
    discrepancy_note: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)
    ]


class ScanRow(BaseModel):
    scan_id: int
    scanned_at: UtcDatetime
    scan_status: ScanStatus
    review_status: ScanReview
    medicine_name: str | None
    content: str | None = Field(description="Null when the code was not about a medicine")
    content_format: str
    gtin: str | None
    batch_number: str | None
    serial_number: str | None
    expiry_date: date | None
    reasons: list[str]
    discrepancy_note: str | None
    reported_by: str | None = Field(description="The professional who reported it")
    admin_remarks: str | None
    reviewed_at: UtcDatetime | None


class ScanList(BaseModel):
    total: int
    items: list[ScanRow]


class ScanReviewRequest(Strict):
    review_status: Literal[ScanReview.UNDER_REVIEW, ScanReview.RESOLVED, ScanReview.DISMISSED]
    admin_remarks: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=2000)
    ] = None
