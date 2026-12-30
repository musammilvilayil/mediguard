"""Price comparison. Only for a package that was checked, and only for whoever checked it."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import AnyVisitor
from app.database.connection import get_db
from app.errors import ApiError
from app.schemas.prices import PriceComparisonOut
from app.services.access import find_permitted
from app.services.pricing import compare
from app.services.retention import is_cleared

router = APIRouter(tags=["prices"])


@router.get("/verifications/{verification_id}/prices", response_model=PriceComparisonOut)
def price_comparison(
    verification_id: int, visitor: AnyVisitor, db: Annotated[Session, Depends(get_db)]
) -> dict:
    """The scanned product with up to nine others of exactly the same formulation."""
    verification = find_permitted(db, visitor, verification_id)
    if is_cleared(verification):
        raise ApiError(
            410, "check_cleared", "The details of this check were deleted. Check the package again."
        )
    answer = compare(db, verification, visitor.user)
    db.commit()
    return answer
