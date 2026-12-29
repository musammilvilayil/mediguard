"""Expert reviews: a suspicious package that a healthcare professional looks at."""

import enum
from datetime import datetime

from sqlalchemy import JSON, TIMESTAMP, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.models.accounts import User
from app.database.models.base import Base, changed, created, enum_column
from app.database.models.checks import Verification


class ExpertReviewStatus(enum.StrEnum):
    PENDING = "PENDING"
    ASSIGNED = "ASSIGNED"
    IN_REVIEW = "IN_REVIEW"
    RESPONSE_SENT = "RESPONSE_SENT"
    CLOSED = "CLOSED"


class ExpertReviewRequest(Base):
    __tablename__ = "expert_review_requests"
    __table_args__ = (
        Index("ix_expert_review_requests_status", "status", "submitted_at"),
        Index("ix_expert_review_requests_professional", "professional_id", "status"),
        Index("ix_expert_review_requests_consumer", "consumer_id", "submitted_at"),
    )

    request_id: Mapped[int] = mapped_column(primary_key=True)
    # MR-1001. Empty only for the moment between saving the row and knowing its number.
    review_number: Mapped[str | None] = mapped_column(String(20), unique=True)
    verification_id: Mapped[int] = mapped_column(
        ForeignKey("verifications.verification_id"), unique=True
    )
    consumer_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    professional_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    status: Mapped[ExpertReviewStatus] = mapped_column(
        enum_column(ExpertReviewStatus, "expert_review_status"),
        server_default=ExpertReviewStatus.PENDING.value,
        default=ExpertReviewStatus.PENDING,
    )
    # The report of the check on the day of the request. Never changed afterwards.
    ai_report: Mapped[dict] = mapped_column(JSON)
    consumer_message: Mapped[str | None] = mapped_column(String(1000))
    submitted_at: Mapped[datetime | None] = created()
    assigned_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    started_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    responded_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    closed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)

    verification: Mapped[Verification] = relationship()
    consumer: Mapped[User] = relationship(foreign_keys=[consumer_id])
    professional: Mapped[User | None] = relationship(foreign_keys=[professional_id])
    response: Mapped["ExpertReviewResponse | None"] = relationship(back_populates="request")

    @validates("ai_report")
    def _keep_the_original(self, _name: str, value: dict) -> dict:
        if self.ai_report is not None:
            raise ValueError("The AI report of a request cannot be changed.")
        return value


class ExpertReviewResponse(Base):
    """What the professional observed. Kept apart from the AI report. A draft until sent_at."""

    __tablename__ = "expert_review_responses"

    response_id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("expert_review_requests.request_id"), unique=True
    )
    professional_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    # As they were on the day of the answer.
    professional_name: Mapped[str] = mapped_column(String(100))
    professional_designation: Mapped[str | None] = mapped_column(String(100))
    package_observations: Mapped[str | None] = mapped_column(Text)
    identified_discrepancies: Mapped[str | None] = mapped_column(Text)
    professional_assessment: Mapped[str | None] = mapped_column(Text)
    recommendations: Mapped[str | None] = mapped_column(Text)
    additional_remarks: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    created_at: Mapped[datetime | None] = created()
    updated_at: Mapped[datetime | None] = changed()

    request: Mapped[ExpertReviewRequest] = relationship(back_populates="response")


class ExpertReviewActivity(Base):
    """Every step of a request, for the admin."""

    __tablename__ = "expert_review_activity"
    __table_args__ = (Index("ix_expert_review_activity_request", "request_id", "created_at"),)

    activity_id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("expert_review_requests.request_id"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    action: Mapped[str] = mapped_column(String(50))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str | None] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime | None] = created()

    actor: Mapped[User | None] = relationship()
