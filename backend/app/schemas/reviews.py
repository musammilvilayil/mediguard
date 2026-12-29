from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.database.models import ApprovalStatus, ExpertReviewStatus, VerificationStatus
from app.schemas.common import FromRow, Strict
from app.schemas.core import UtcDatetime

Remark = Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=5000)]


class ReviewSubmission(Strict):
    verification_id: int
    consumer_message: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=1000)
    ] = Field(default=None, description="What worries the person, if they want to say it")


class ObservationsRequest(Strict):
    """The professional's own words. The AI report is not among them and cannot be changed."""

    package_observations: Remark = None
    identified_discrepancies: Remark = None
    professional_assessment: Remark = None
    recommendations: Remark = None
    additional_remarks: Remark = None


class AssignRequest(Strict):
    professional_id: int
    note: Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=500)] = None


class CloseRequest(Strict):
    note: Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=500)] = None


class ReviewRow(BaseModel):
    review_number: str
    verification_id: int
    medicine_name: str | None
    ai_status: VerificationStatus
    status: ExpertReviewStatus
    submitted_at: UtcDatetime
    responded_at: UtcDatetime | None
    consumer_name: str | None = Field(description="Only for professionals and admins")
    professional_name: str | None


class ReviewList(BaseModel):
    total: int
    items: list[ReviewRow]


class ReviewCounts(BaseModel):
    """`in_progress` is assigned or being reviewed, `completed` is answered or closed."""

    total: int
    pending: int
    in_progress: int
    completed: int


class ResponseOut(FromRow):
    professional_name: str
    professional_designation: str | None
    package_observations: str | None
    identified_discrepancies: str | None
    professional_assessment: str | None
    recommendations: str | None
    additional_remarks: str | None
    sent_at: UtcDatetime | None = Field(description="Null while it is a draft")
    updated_at: UtcDatetime | None


class ActivityOut(BaseModel):
    action: str
    by: str | None
    from_status: str | None
    to_status: str | None
    note: str | None
    at: UtcDatetime


class ConsumerDetails(BaseModel):
    full_name: str
    email: str
    phone: str | None


class ReviewOut(ReviewRow):
    image_url: str
    consumer_message: str | None
    ai_report: dict = Field(description="The report of the check, as it was on the day it was sent")
    consumer: ConsumerDetails | None = Field(description="Only for professionals and admins")
    assigned_at: UtcDatetime | None
    started_at: UtcDatetime | None
    closed_at: UtcDatetime | None
    response: ResponseOut | None = Field(description="Consumers see it once it is sent")
    activity: list[ActivityOut] = Field(description="Only for admins")
    can_answer: bool
    can_close: bool


class Workload(BaseModel):
    user_id: int
    full_name: str
    designation: str | None
    organisation: str | None
    is_active: bool
    approval_status: ApprovalStatus
    open: int
    completed: int
    median_hours: float | None = Field(description="From assignment to answer")
    last_activity: UtcDatetime | None


class NotificationOut(FromRow):
    notification_id: int
    kind: str
    title: str
    message: str
    link: str | None
    is_read: bool
    created_at: UtcDatetime


class NotificationList(BaseModel):
    total: int
    unread: int
    items: list[NotificationOut]
