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

from app.database.models import (
    ApprovalStatus,
    ExpertReviewStatus,
    ReviewStatus,
    Role,
    VerificationStatus,
)


def _as_utc(value: datetime) -> datetime:
    """MySQL returns TIMESTAMP without a zone. The connection always uses UTC, so say so."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]
Email = Annotated[EmailStr, Field(max_length=150), AfterValidator(str.lower)]


FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Phone = Annotated[str, StringConstraints(pattern=r"^\+?[0-9][0-9 ()-]{5,18}$")]
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]


def _text(length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=length)


Designation = Annotated[str, _text(100)]
Organisation = Annotated[str, _text(150)]
RegistrationNumber = Annotated[str, _text(60)]


class RegisterRequest(BaseModel):
    # Unknown fields are refused, so sending "role": "ADMIN" is an error, not silently dropped.
    model_config = ConfigDict(extra="forbid")

    full_name: FullName
    email: Email
    password: NewPassword
    phone: Phone | None = None


class ProfessionalRequest(RegisterRequest):
    """An admin looks at it before the account can review packages."""

    designation: Designation
    organisation: Organisation
    registration_number: RegistrationNumber


class ProfileRequest(BaseModel):
    """What people may change about themselves. The email and role are not among it."""

    model_config = ConfigDict(extra="forbid")

    full_name: FullName
    phone: Phone | None = None
    designation: Designation | None = None
    organisation: Organisation | None = None


class PasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: Annotated[str, Field(min_length=1, max_length=128)]
    new_password: NewPassword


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
    designation: str | None
    organisation: str | None
    registration_number: str | None
    approval_status: ApprovalStatus
    is_active: bool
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
    # Checks from before the score existed have none.
    score: int | None = Field(default=None, description="0 (unusable) to 100 (nothing wrong)")
    coverage: float | None = Field(default=None, description="Share of the photo with the package")


FieldName = Literal[
    "medicine_name",
    "composition",
    "batch_number",
    "manufacturer",
    "manufacturing_date",
    "expiry_date",
]
Source = Literal["photo", "qr", "ai", "typed"]


class FieldMatchOut(BaseModel):
    field: FieldName
    status: Literal["exact", "partial", "conflicting", "unavailable"]
    read: str | None = Field(description="As printed on the package")
    reference: str | None = Field(description="As recorded")
    note: str
    area: list[tuple[float, float]] = Field(
        default=[],
        description="Corners of the print in the photo, as shares of its width and height",
    )
    source: Source | None = Field(default=None, description="Where the value comes from")
    confidence: float | None = Field(default=None, description="How clearly it was read, 0 to 1")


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
    finding: str = Field(description="What was found, in one sentence")
    actor_role: Role = Field(description="Who made the check. Without an account: CONSUMER")
    confidence: int | None = Field(description="How complete the evidence is, 0 to 100")


class HistoryItem(VerificationBrief):
    flagged: bool
    conflicts: list[str] = Field(description="The details that differ from the record")
    has_notes: bool = Field(description="An admin wrote a note. Always false for others")


class CheckProgress(BaseModel):
    step: Literal["waiting", "quality", "detection", "ocr", "cnn", "opinion", "matching"] | None


class VerificationList(BaseModel):
    total: int
    items: list[HistoryItem]


class QrOut(BaseModel):
    found: bool = False
    payload: str | None = None
    batch: str | None = None


class OpinionOut(BaseModel):
    """Google Gemini's opinion. It never decides a result alone."""

    status: Literal["not_configured", "skipped", "failed", "done"] = "not_configured"
    model: str | None = None
    verdict: Literal["GENUINE", "SUSPICIOUS", "UNCERTAIN"] | None = None
    score: int | None = Field(default=None, description="0 (signs of a fake) to 100 (none)")
    issues: list[str] = []
    evidence: list[str] = []


class ReadField(BaseModel):
    value: str = Field(description="As printed. Send it back changed or unchanged")
    confidence: float
    source: Source
    labelled: bool = Field(description="False when the app had to guess what the print means")
    area: list[tuple[float, float]] = Field(
        default=[],
        description="Corners of the print in the photo, as shares of its width and height",
    )


class PreviewOut(BaseModel):
    """What one photo says. Nothing is saved."""

    quality: QualityOut
    steps: dict[str, str]
    fields: dict[FieldName, ReadField | None]
    text_lines: int
    text_confidence: float | None = Field(description="Average over all lines, 0 to 1")
    qr: QrOut
    opinion: OpinionOut
    explanation: str | None = Field(description="Why the photo cannot be used, if it cannot")


class VisualOut(BaseModel):
    """0 (clear signs of a fake) to 100 (no signs of one). Null when nothing looked at it."""

    score: int | None = None
    model: int | None = None
    gemini: int | None = None
    gemini_weight: float = 0.5


class IngredientOut(BaseModel):
    """An active ingredient, and what an official label says it is used for."""

    name: str
    uses: str | None
    source: str | None


class MatchedBatch(BaseModel):
    """The reference record that the package was matched with."""

    medicine_name: str
    generic_name: str | None
    strength: str | None
    dosage_form: str | None
    manufacturer: str
    country: str | None
    batch_number: str
    manufacturing_date: date | None
    expiry_date: date | None


class ReviewBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    review_number: str
    status: ExpertReviewStatus


class VerificationOut(VerificationBrief):
    image_url: str
    clear_date: UtcDatetime | None = Field(description="When the photo and text will be deleted")
    is_owner: bool
    access_pass: str | None = Field(
        default=None,
        description="Only for a new check without an account. Send it as X-Check-Pass to open "
        "this check again",
    )
    explanation: str
    next_step: str = Field(description="What to do about what was found")
    ingredients: list[IngredientOut] = Field(
        description="Active ingredients on the package, or of the medicine"
    )
    recommendation: str
    confidence_meaning: str
    expired: bool
    issues: list[str]
    evidence: list[str]
    warnings: list[str]
    disclaimer: str = DISCLAIMER
    steps: dict[str, str] = Field(description="What happened in each step of the check")
    quality: QualityOut
    fields: list[FieldMatchOut]
    other_fields: list[FieldMatchOut]
    fields_edited_by_user: dict[str, str | None] = Field(
        description="Details that were changed by hand, with what the photo said"
    )
    record: MatchedBatch | None
    qr: QrOut
    opinion: OpinionOut
    visual: VisualOut
    models: dict[str, str]
    yolo_detected: bool
    cnn_score: float | None
    cnn_available: bool
    cnn_meaning: str
    database_match: bool | None
    reports: list[ReportBrief]
    medicine_id: int | None = Field(description="The same medicine in the medicine search")
    expert_review: ReviewBrief | None = Field(description="The request to a professional, if any")
    analysis: dict | None = Field(
        default=None, description="Only for healthcare professionals and admins"
    )
    professional_notes: str | None = Field(default=None, description="Only for admins")
    notes_by: str | None = None
    notes_at: UtcDatetime | None = None


class ExternalSource(BaseModel):
    title: str
    url: str


class ExternalOut(BaseModel):
    """Background reading about the medicine name. It has no influence on the result."""

    status: Literal["not_configured", "nothing_found", "failed", "done"]
    label: str
    active_ingredient: str | None
    usual_use: str | None
    is_real_product: Literal["yes", "no", "unclear"] | None
    alerts: list[str]
    sources: list[ExternalSource]
    searches: list[str]


# --- Reports -----------------------------------------------------------------------

LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class NotesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    professional_notes: LongText | None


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
    reporter_name: str | None = Field(description="Null for somebody without an account")
    reporter_role: Role
    reviewed_by: int | None
    reviewer_name: str | None


class AdminReportList(BaseModel):
    total: int
    items: list[AdminReport]


# --- Admin -------------------------------------------------------------------------


class UserChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role | None = None
    is_active: bool | None = None
    approval_status: ApprovalStatus | None = None
    full_name: FullName | None = None
    phone: Phone | None = None
    designation: Designation | None = None
    organisation: Organisation | None = None
    registration_number: RegistrationNumber | None = None

    @model_validator(mode="after")
    def _something(self) -> "UserChange":
        if not self.model_fields_set:
            raise ValueError("Say what to change.")
        return self


class StaffRequest(BaseModel):
    """Consumers register themselves, so admins only add staff."""

    model_config = ConfigDict(extra="forbid")

    full_name: FullName
    email: Email
    password: NewPassword
    role: Literal[Role.HEALTHCARE_PROFESSIONAL, Role.ADMIN]
    phone: Phone | None = None
    designation: Designation | None = None
    organisation: Organisation | None = None
    registration_number: RegistrationNumber | None = None


class ManufacturerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, _text(150)]
    country: Annotated[str, _text(80)] | None = None
    address: Annotated[str, _text(300)] | None = None


class ManufacturerOut(BaseModel):
    manufacturer_id: int
    name: str
    country: str | None
    address: str | None
    medicine_count: int


class ManufacturerList(BaseModel):
    total: int
    items: list[ManufacturerOut]


class IngredientAmount(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    name: Annotated[str, _text(150)]
    strength: Annotated[str, _text(50)] | None = None


class MedicineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medicine_name: Annotated[str, _text(150)]
    brand_name: Annotated[str, _text(150)] | None = None
    manufacturer: Annotated[
        str, _text(150), Field(description="A name that is not known yet is added")
    ]
    generic_name: Annotated[str, _text(150)] | None = None
    dosage_form: Annotated[str, _text(50)] | None = None
    strength: Annotated[str, _text(50)] | None = None
    ingredients: list[IngredientAmount] | None = Field(
        default=None,
        max_length=20,
        description="Left out: taken from the generic name and strength",
    )
    route: Annotated[str, _text(50)] | None = None
    release_type: Annotated[str, _text(50)] | None = None
    therapeutic_category: Annotated[str, _text(150)] | None = None
    source_id: int | None = None
    source_url: Annotated[str, StringConstraints(max_length=500, pattern=r"^https?://\S+$")] | (
        None
    ) = None
    source_reference: Annotated[str, _text(255)] | None = None


class MedicineOut(BaseModel):
    medicine_id: int
    medicine_name: str
    brand_name: str | None
    generic_name: str | None
    manufacturer_id: int
    manufacturer: str
    dosage_form: str | None
    strength: str | None
    ingredients: list[IngredientAmount]
    route: str | None
    release_type: str | None
    therapeutic_category: str | None
    source_id: int | None
    source_name: str | None
    source_url: str | None
    source_reference: str | None
    last_verified: date | None
    is_demo: bool
    comparable: bool = Field(description="Enough is known to compare its price with others")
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
    by_role: dict[Role, int] = Field(description="Who made the checks, by role")
    mine: dict[VerificationStatus, int] = Field(description="Your own checks in this period")
    waiting: dict[
        Literal["unassigned_reviews", "open_reports", "code_reviews", "new_professionals"], int
    ] = Field(description="Work for an admin")


class Activity(BaseModel):
    kind: Literal["check", "report", "review", "registration"]
    at: UtcDatetime
    by: str | None = Field(description="Null for somebody without an account")
    subject: int | None = Field(description="The check's number, if there is one")


class AdminStats(BaseModel):
    verifications: VerificationStats
    users_by_role: dict[Role, int]
    reports_by_status: dict[ReviewStatus, int]
    medicines: int
    batches: int
    manufacturers: int
    activity: list[Activity]


# --- Activity log and settings ----------------------------------------------------------


class AuditEventOut(BaseModel):
    event_id: int
    event_type: str
    event_data: dict | None
    created_at: UtcDatetime
    actor_user_id: int | None
    actor_name: str | None = Field(description="Null for what the system did by itself")


class AuditEventList(BaseModel):
    total: int
    items: list[AuditEventOut]


class DemoAccount(BaseModel):
    name: str
    role: Role
    email: str
    password: str


class Features(BaseModel):
    gemini: bool = Field(description="Photos are also sent to Google Gemini for an opinion")
    demo_accounts: list[DemoAccount] = Field(description="Empty in production")
    anonymous_hours: int = Field(description="How long a check without an account can be opened")
