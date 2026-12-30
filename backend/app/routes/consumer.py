"""The dashboard of a consumer: the review requests that this person sent."""

from fastapi import APIRouter

from app.auth.dependencies import CurrentUser
from app.models import ExpertReviewRequest, ExpertReviewStatus
from app.routes.expert_reviews import Db, Group, Limit, Offset
from app.schemas.reviews import ReviewList
from app.services import expert_review as reviews

router = APIRouter(prefix="/expert-reviews", tags=["consumer"])


@router.get("/mine", response_model=ReviewList)
def mine(
    user: CurrentUser,
    db: Db,
    status: ExpertReviewStatus | None = None,
    group: Group | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    """The requests that this person sent."""
    query = reviews.requests(status, group).where(ExpertReviewRequest.consumer_id == user.user_id)
    return reviews.listed(db, user, query, limit, offset)
