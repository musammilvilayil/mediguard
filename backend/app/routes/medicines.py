"""Medicine Information Search. For everybody."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth.dependencies import AnyVisitor
from app.database.connection import get_db
from app.schemas.medicines import MedicinePage, SearchResult, Suggestion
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
    count_search(db, visitor, "general", total, offset)
    return {"total": total, "items": items}


@router.get("/medicines/{medicine_id}", response_model=MedicinePage)
def medicine(medicine_id: int, db: Db) -> dict:
    return medicines.medicine_page(db, medicine_id)


def count_search(db: Session, visitor: AnyVisitor, section: str, total: int, offset: int) -> None:
    """For the totals on the admin pages. What somebody searched for is nobody's business."""
    if offset == 0:
        record(db, visitor.user, Event.MEDICINES_SEARCHED, section=section, found=total > 0)
        db.commit()
