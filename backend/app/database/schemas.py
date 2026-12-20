"""Request and response shapes."""

from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from app.database.models import ReviewStatus, Role, VerificationStatus


def _as_utc(value: datetime) -> datetime:
    """MySQL returns TIMESTAMP without a zone. The connection always uses UTC, so say so."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]
Email = Annotated[EmailStr, Field(max_length=150), AfterValidator(str.lower)]


class RegisterRequest(BaseModel):
    # Unknown fields are refused, so sending "role": "ADMIN" is an error, not silently dropped.
    model_config = ConfigDict(extra="forbid")

    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    email: Email
    password: Annotated[str, Field(min_length=10, max_length=128)]
    phone: Annotated[str, StringConstraints(pattern=r"^\+?[0-9][0-9 ()-]{5,18}$")] | None = None


class LoginRequest(BaseModel):
    email: Email
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    full_name: str
    email: str
    role: Role
    phone: str | None
    created_at: UtcDatetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 (the scheme name, not a secret)
    expires_in: int = Field(description="Seconds until the token stops working")
    user: UserOut


class UserList(BaseModel):
    total: int
    items: list[UserOut]


DISCLAIMER = (
    "Preliminary screening only, not laboratory confirmation. Ask a pharmacist, the manufacturer "
    "or your medicines regulator, and do not change your medication because of this result."
)


class QualityIssueOut(BaseModel):
    code: str
    severity: Literal["blocking", "warning"]
    message: str
    tip: str


class QualityOut(BaseModel):
    usable: bool
    width: int
    height: int
    sharpness: float
    brightness: float
    contrast: float
    glare_ratio: float
    issues: list[QualityIssueOut]


class FieldMatchOut(BaseModel):
    field: Literal["medicine_name", "batch_number", "manufacturing_date", "expiry_date"]
    status: Literal["exact", "partial", "conflicting", "unavailable"]
    read: str | None = Field(description="As printed on the package")
    reference: str | None = Field(description="As recorded")
    note: str
    area: list[tuple[float, float]] = Field(
        default=[],
        description="Corners of the print in the photo, as shares of its width and height",
    )


class ReportBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    report_id: int
    report_reason: str
    review_status: ReviewStatus
    admin_remarks: str | None
    reported_at: UtcDatetime
    reviewed_at: UtcDatetime | None


class VerificationBrief(BaseModel):
    verification_id: int
    verification_status: VerificationStatus
    verification_date: UtcDatetime
    ocr_medicine_name: str | None
    ocr_batch_number: str | None
    ocr_manufacturing_date: date | None
    ocr_expiry_date: date | None
    cleared: bool = Field(
        description="The photo and the text read from it were deleted on schedule"
    )


class HistoryItem(VerificationBrief):
    flagged: bool
    conflicts: list[str] = Field(description="The details that differ from the record")


class CheckProgress(BaseModel):
    step: Literal["waiting", "quality", "detection", "ocr", "cnn", "matching"] | None


class VerificationList(BaseModel):
    total: int
    items: list[HistoryItem]


class VerificationOut(VerificationBrief):
    image_url: str
    clear_date: UtcDatetime | None = Field(description="When the photo and text will be deleted")
    is_owner: bool
    explanation: str
    warnings: list[str]
    disclaimer: str = DISCLAIMER
    steps: dict[str, str] = Field(description="What happened in each step of the check")
    quality: QualityOut
    fields: list[FieldMatchOut]
    yolo_detected: bool
    cnn_score: float | None
    cnn_available: bool
    cnn_meaning: str
    database_match: bool | None
    reports: list[ReportBrief]
    analysis: dict | None = Field(
        default=None, description="Only for healthcare professionals and admins"
    )


# --- Reports -----------------------------------------------------------------------

LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verification_id: int
    report_reason: Annotated[LongText, Field(min_length=5)]


class MyReport(ReportBrief):
    verification_id: int


class MyReportList(BaseModel):
    total: int
    items: list[MyReport]


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: Literal[ReviewStatus.UNDER_REVIEW, ReviewStatus.RESOLVED, ReviewStatus.DISMISSED]
    admin_remarks: LongText | None = None


class AdminReport(MyReport):
    verification_status: VerificationStatus
    ocr_medicine_name: str | None
    ocr_batch_number: str | None
    reporter_name: str
    reporter_role: Role
    reviewed_by: int | None
    reviewer_name: str | None


class AdminReportList(BaseModel):
    total: int
    items: list[AdminReport]


# --- Admin -------------------------------------------------------------------------


class RoleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role


def _text(length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=length)


class MedicineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medicine_name: Annotated[str, _text(150)]
    manufacturer: Annotated[str, _text(150)]
    generic_name: Annotated[str, _text(150)] | None = None
    dosage_form: Annotated[str, _text(50)] | None = None
    strength: Annotated[str, _text(50)] | None = None


class MedicineOut(BaseModel):
    medicine_id: int
    medicine_name: str
    generic_name: str | None
    manufacturer: str
    dosage_form: str | None
    strength: str | None
    batch_count: int


class MedicineList(BaseModel):
    total: int
    items: list[MedicineOut]


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batch_number: Annotated[str, _text(100), StringConstraints(pattern=r"[A-Za-z0-9]")]
    manufacturing_date: date | None = None
    expiry_date: date | None = None
    reference_code: Annotated[str, _text(150)] | None = None

    @model_validator(mode="after")
    def _dates_in_order(self) -> "BatchRequest":
        made, expires = self.manufacturing_date, self.expiry_date
        if made and expires and expires < made:
            raise ValueError("The expiry date is before the manufacturing date.")
        return self


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: int
    medicine_id: int
    batch_number: str
    manufacturing_date: date | None
    expiry_date: date | None
    reference_code: str | None


# --- Statistics ----------------------------------------------------------------------


class DailyCount(BaseModel):
    day: date
    APPEARS_GENUINE: int
    SUSPICIOUS: int
    UNABLE_TO_VERIFY: int


class MedicineCount(BaseModel):
    medicine_name: str
    count: int


class VerificationStats(BaseModel):
    days: int
    total: int
    by_status: dict[VerificationStatus, int]
    daily: list[DailyCount]
    top_suspicious: list[MedicineCount]
    conflicts: dict[str, int] = Field(
        description="How many suspicious checks differed in each detail"
    )


class Activity(BaseModel):
    kind: Literal["check", "report", "review", "registration"]
    at: UtcDatetime
    by: str
    subject: int | None = Field(description="The check's number, if there is one")


class AdminStats(BaseModel):
    verifications: VerificationStats
    users_by_role: dict[Role, int]
    reports_by_status: dict[ReviewStatus, int]
    medicines: int
    batches: int
    activity: list[Activity]
