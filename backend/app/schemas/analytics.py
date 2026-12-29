from datetime import date

from pydantic import BaseModel, Field

from app.schemas.core import UtcDatetime
from app.schemas.reviews import ReviewCounts


class DailyUse(BaseModel):
    day: date
    verifications: int
    qr_scans: int
    medicine_searches: int
    price_comparisons: int
    expert_reviews: int


class UserActivity(BaseModel):
    signed_in: int = Field(description="Different people")
    sign_ins: int
    failed_sign_ins: int
    registered: int


class Usage(BaseModel):
    days: int
    totals: dict[str, int]
    daily: list[DailyUse]
    verification_results: dict[str, int]
    scan_results: dict[str, int]
    searches: dict[str, int]
    reviews: ReviewCounts
    reviews_by_status: dict[str, int]
    median_answer_hours: float | None
    users: UserActivity
    database_updates: dict[str, int]
    last_import: UtcDatetime | None
