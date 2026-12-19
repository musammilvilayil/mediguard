"""Request and response shapes."""

from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.database.models import Role, VerificationStatus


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


class VerificationOut(BaseModel):
    verification_id: int
    verification_status: VerificationStatus
    verification_date: UtcDatetime
    image_url: str
    explanation: str
    disclaimer: str = DISCLAIMER
    steps: dict[str, str] = Field(description="What happened in each step of the check")
    quality: QualityOut
    ocr_medicine_name: str | None
    ocr_batch_number: str | None
    ocr_manufacturing_date: date | None
    ocr_expiry_date: date | None
    yolo_detected: bool
    cnn_score: float | None
    database_match: bool | None
