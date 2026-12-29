"""Medicine Information Search and the Rare Disease-Related Medicine Finder. For everybody."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth.dependencies import AnyVisitor
from app.database.connection import get_db
from app.schemas.medicines import (
    MedicinePage,
    RareFilters,
    RarePage,
    RareResult,
    SearchResult,
    Suggestion,
)
from app.services import medicines
from app.services.audit import Event, record
from app.services.limits import Limits, get_limits

router = APIRouter(tags=["medicines"])
Db = Annotated[Session, Depends(get_db)]
Limited = Annotated[Limits, Depends(get_limits)]
Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=10_000)]
Name = Annotated[str | None, Query(max_length=150)]


@router.get("/medicines/suggestions", response_model=list[Suggestion])
def suggestions(
    db: Db,
    request: Request,
    limits: Limited,
    q: Annotated[str, Query(min_length=2, max_length=100)],
    rare: bool = False,
) -> list[dict]:
    """While somebody types: medicines, brands, generic names and active ingredients."""
    limits.before_search(request)
    return medicines.suggest(db, q, rare)


@router.get("/medicines", response_model=SearchResult)
def search(
    db: Db,
    request: Request,
    limits: Limited,
    visitor: AnyVisitor,
    q: Annotated[str, Query(min_length=2, max_length=100, description="Part of a name is enough")],
    manufacturer: Name = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    limits.before_search(request)
    total, items = medicines.search(db, q, manufacturer, limit, offset)
    _count(db, visitor, "general", total, offset)
    return {"total": total, "items": items}


@router.get("/medicines/{medicine_id}", response_model=MedicinePage)
def medicine(medicine_id: int, db: Db) -> dict:
    return medicines.medicine_page(db, medicine_id)


@router.get("/rare-medicines", response_model=RareResult)
def rare_medicines(
    db: Db,
    request: Request,
    limits: Limited,
    visitor: AnyVisitor,
    q: Annotated[str | None, Query(max_length=100, description="Medicine, not disease")] = None,
    manufacturer: Name = None,
    country: Annotated[str | None, Query(pattern=r"^[A-Z]{2}$")] = None,
    status: Literal[medicines.RARE_STATUSES] | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    """The whole list, or a part of it. It searches medicines, never diseases."""
    limits.before_search(request)
    total, items = medicines.rare_search(db, q, manufacturer, country, status, limit, offset)
    if q and q.strip():
        _count(db, visitor, "rare", total, offset)
    return {"total": total, "items": items}


@router.get("/rare-medicines/filters", response_model=RareFilters)
def rare_filters(db: Db) -> dict:
    return medicines.rare_filters(db)


@router.get("/rare-medicines/{medicine_id}", response_model=RarePage)
def rare_medicine(medicine_id: int, db: Db) -> dict:
    return medicines.rare_page(db, medicine_id)


def _count(db: Session, visitor: AnyVisitor, section: str, total: int, offset: int) -> None:
    """For the totals on the admin pages. What somebody searched for is nobody's business."""
    if offset == 0:
        record(db, visitor.user, Event.MEDICINES_SEARCHED, section=section, found=total > 0)
        db.commit()
