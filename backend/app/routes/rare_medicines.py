"""The Rare Disease-Related Medicine Finder. For everybody."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from app.auth.dependencies import AnyVisitor
from app.routes.medicines import Db, Limit, Limited, Name, Offset, count_search
from app.schemas.medicines import RareFilters, RarePage, RareResult
from app.services import rare_medicines as rare

router = APIRouter(tags=["rare medicines"])


@router.get("/rare-medicines", response_model=RareResult)
def rare_medicines(
    db: Db,
    request: Request,
    limits: Limited,
    visitor: AnyVisitor,
    q: Annotated[str | None, Query(max_length=100, description="Medicine, not disease")] = None,
    manufacturer: Name = None,
    country: Annotated[str | None, Query(pattern=r"^[A-Z]{2}$")] = None,
    status: Literal[rare.RARE_STATUSES] | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    """The whole list, or a part of it. It searches medicines, never diseases."""
    limits.before_search(request)
    total, items = rare.rare_search(db, q, manufacturer, country, status, limit, offset)
    if q and q.strip():
        count_search(db, visitor, "rare", total, offset)
    return {"total": total, "items": items}


@router.get("/rare-medicines/filters", response_model=RareFilters)
def rare_filters(db: Db) -> dict:
    return rare.rare_filters(db)


@router.get("/rare-medicines/{medicine_id}", response_model=RarePage)
def rare_medicine(medicine_id: int, db: Db) -> dict:
    return rare.rare_page(db, medicine_id)
