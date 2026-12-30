"""Price comparison: for a medicine from the search, open to everybody, and for a package that was
checked, only for whoever checked it."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import AnyVisitor
from app.database.connection import get_db
from app.errors import ApiError
from app.schemas.prices import PriceComparisonOut
from app.services.access import find_permitted
from app.services.medicines import find_medicine
from app.services.pricing import compare, compare_medicine
from app.services.retention import is_cleared

router = APIRouter(tags=["prices"])
Db = Annotated[Session, Depends(get_db)]


@router.get("/medicines/{medicine_id}/prices", response_model=PriceComparisonOut)
def medicine_prices(medicine_id: int, db: Db) -> dict:
    """The chosen medicine, up to nine others of exactly the same formulation, and the two of them
    with the lowest prices."""
    return compare_medicine(db, find_medicine(db, medicine_id))


@router.get("/verifications/{verification_id}/prices", response_model=PriceComparisonOut)
def price_comparison(verification_id: int, visitor: AnyVisitor, db: Db) -> dict:
    """The scanned product with up to nine others of exactly the same formulation."""
    verification = find_permitted(db, visitor, verification_id)
    if is_cleared(verification):
        raise ApiError(
            410, "check_cleared", "The details of this check were deleted. Check the package again."
        )
    answer = compare(db, verification, visitor.user)
    db.commit()
    return answer
