"""Expert reviews: sending a request, and what both sides may do with it."""

import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import AnyVisitor, CurrentUser, Visitor
from app.database.connection import get_db
from app.errors import ApiError
from app.models import ExpertReviewRequest, ExpertReviewStatus, Role
from app.routes.verification import full_verification
from app.schemas.core import VerificationOut
from app.schemas.reviews import (
    CloseRequest,
    ReviewCounts,
    ReviewOut,
    ReviewSubmission,
)
from app.services import expert_review as reviews
from app.services.access import find_permitted

router = APIRouter(prefix="/expert-reviews", tags=["expert reviews"])
Db = Annotated[Session, Depends(get_db)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Group = Literal["pending", "in_progress", "completed"]


@router.post("", status_code=201, response_model=ReviewOut)
def submit(body: ReviewSubmission, user: CurrentUser, visitor: AnyVisitor, db: Db) -> dict:
    """Sends a suspicious check to the experts. For a check made without an account, send its
    X-Check-Pass too: it then belongs to this account, and the photo is not uploaded again."""
    verification = find_permitted(db, visitor, body.verification_id)
    if not visitor.owns(verification):
        raise ApiError(404, "verification_not_found", "There is no such check in your account.")
    report = _report(db, verification, visitor)
    request = reviews.submit(db, user, verification, report, body.consumer_message)
    db.commit()
    return reviews.full(db, request, user)


def _report(db: Session, verification, visitor: Visitor) -> dict:
    """What the check said, with the detailed analysis, frozen on this day."""
    shown = VerificationOut.model_validate(full_verification(db, verification, visitor))
    report = jsonable_encoder(shown)
    # These belong to the moment or to the account, not to the check.
    for name in ("access_pass", "is_owner", "image_url", "clear_date", "reports", "analysis"):
        report.pop(name, None)
    for name in ("professional_notes", "notes_by", "notes_at", "expert_review"):
        report.pop(name, None)
    analysis = json.loads(verification.details.ai_analysis)
    report["analysis"] = {
        name: analysis.get(name) for name in ("reason", "detection", "ocr", "cnn", "timings_ms")
    }
    return report


@router.get("/counts", response_model=ReviewCounts)
def counts(user: CurrentUser, db: Db) -> dict:
    """For the dashboard. Pending is, for a professional, assigned but not yet begun."""
    if user.role is Role.CONSUMER:
        return reviews.counts(db, ExpertReviewRequest.consumer_id == user.user_id)
    own = select(ExpertReviewRequest.status).where(
        ExpertReviewRequest.professional_id == user.user_id
    )
    statuses = db.scalars(own).all() if user.is_approved else []
    return {
        "total": len(statuses),
        "pending": statuses.count(ExpertReviewStatus.ASSIGNED),
        "in_progress": statuses.count(ExpertReviewStatus.IN_REVIEW),
        "completed": sum(status in reviews.COMPLETED for status in statuses),
    }


@router.get("/{number}", response_model=ReviewOut)
def one(number: str, user: CurrentUser, db: Db) -> dict:
    return reviews.full(db, reviews.find(db, user, number), user)


@router.post("/{number}/close", response_model=ReviewOut)
def close(number: str, body: CloseRequest, user: CurrentUser, db: Db) -> dict:
    """By the person who asked, once there is an answer."""
    request = reviews.find(db, user, number)
    if user.user_id != request.consumer_id and user.role is not Role.ADMIN:
        raise ApiError(403, "role_not_allowed", "Only the person who asked can close it.")
    reviews.close(db, user, request, body.note)
    db.commit()
    return reviews.full(db, request, user)
