"""The dashboard of a healthcare professional: the assigned requests, and answering them."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import require_roles
from app.models import ExpertReviewRequest, ExpertReviewStatus, Role, User
from app.routes.expert_reviews import Db, Group, Limit, Offset
from app.schemas.reviews import ObservationsRequest, ReviewList, ReviewOut
from app.services import expert_review as reviews

router = APIRouter(prefix="/expert-reviews", tags=["professionals"])
Professional = Annotated[User, Depends(require_roles(Role.HEALTHCARE_PROFESSIONAL))]


@router.get("/assigned", response_model=ReviewList)
def assigned(
    user: Professional,
    db: Db,
    status: ExpertReviewStatus | None = None,
    group: Group | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Number, medicine, name")] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    """The requests that an admin gave to this professional."""
    query = reviews.requests(status, group, q).where(
        ExpertReviewRequest.professional_id == user.user_id
    )
    return reviews.listed(db, user, query, limit, offset)


@router.post("/{number}/start", response_model=ReviewOut)
def start(number: str, user: Professional, db: Db) -> dict:
    request = reviews.find(db, user, number)
    reviews.start(db, user, request)
    db.commit()
    return reviews.full(db, request, user)


@router.put("/{number}/draft", response_model=ReviewOut)
def save_draft(number: str, body: ObservationsRequest, user: Professional, db: Db) -> dict:
    """Only this professional can read it until it is sent."""
    request = reviews.find(db, user, number)
    reviews.save_draft(db, user, request, body.model_dump())
    db.commit()
    return reviews.full(db, request, user)


@router.post("/{number}/send", response_model=ReviewOut)
def send(number: str, body: ObservationsRequest, user: Professional, db: Db) -> dict:
    """Sends the answer to the person who asked. It cannot be changed afterwards."""
    request = reviews.find(db, user, number)
    reviews.send(db, user, request, body.model_dump())
    db.commit()
    return reviews.full(db, request, user)
