"""Expert reviews and scanned codes, for admins. Mounted under /admin, which checks the role."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.database.connection import get_db
from app.errors import ApiError
from app.models import (
    ExpertReviewRequest,
    ExpertReviewStatus,
    Medicine,
    QrScan,
    ScanReview,
    ScanStatus,
)
from app.routes.qr_scanner import scan_list
from app.schemas.codes import ScanList, ScanReviewRequest, ScanRow
from app.schemas.reviews import AssignRequest, ReviewList, ReviewOut, Workload
from app.services import expert_review as reviews
from app.services.audit import Event, record

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Search = Annotated[str | None, Query(max_length=100)]


@router.get("/expert-reviews", response_model=ReviewList)
def all_reviews(
    user: CurrentUser,
    db: Db,
    status: ExpertReviewStatus | None = None,
    group: Literal["pending", "in_progress", "completed"] | None = None,
    professional_id: int | None = None,
    q: Search = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    query = reviews.requests(status, group, q)
    if professional_id:
        query = query.where(ExpertReviewRequest.professional_id == professional_id)
    return reviews.listed(db, user, query, limit, offset)


@router.get("/expert-reviews/professionals", response_model=list[Workload])
def professionals(db: Db) -> list[dict]:
    """Who has how much to do, and how long their answers take."""
    return reviews.workloads(db)


@router.post("/expert-reviews/{number}/assign", response_model=ReviewOut)
def assign(number: str, body: AssignRequest, user: CurrentUser, db: Db) -> dict:
    """Every request already goes to a clinician. This takes it from one and gives it to another."""
    request = reviews.find(db, user, number)
    reviews.assign(db, user, request, body.professional_id, body.note)
    db.commit()
    return reviews.full(db, request, user)


# --- Scanned codes --------------------------------------------------------------------------


@router.get("/qr-scans", response_model=ScanList)
def scans(
    db: Db,
    scan_status: ScanStatus | None = None,
    review_status: ScanReview | None = None,
    reported: bool | None = None,
    q: Search = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    query = select(QrScan).outerjoin(QrScan.medicine)
    if scan_status:
        query = query.where(QrScan.scan_status == scan_status)
    if review_status:
        query = query.where(QrScan.review_status == review_status)
    if reported is not None:
        note = QrScan.discrepancy_note
        query = query.where(note.is_not(None) if reported else note.is_(None))
    if q and q.strip():
        columns = Medicine.medicine_name, QrScan.gtin, QrScan.batch_number, QrScan.serial_number
        query = query.where(or_(*(c.icontains(q.strip(), autoescape=True) for c in columns)))
    return scan_list(db, query, limit, offset)


@router.patch("/qr-scans/{scan_id}", response_model=ScanRow)
def review_scan(scan_id: int, body: ScanReviewRequest, user: CurrentUser, db: Db) -> dict:
    """What an admin found out about a code that is not registered or does not fit."""
    scan = db.get(QrScan, scan_id)
    if scan is None:
        raise ApiError(404, "scan_not_found", "There is no such scan.")
    if scan.review_status is ScanReview.NOT_NEEDED:
        raise ApiError(409, "nothing_to_review", "There was nothing wrong with this scan.")
    scan.review_status = body.review_status
    if body.admin_remarks is not None:
        scan.admin_remarks = body.admin_remarks or None
    scan.reviewed_by = user.user_id
    scan.reviewed_at = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    record(db, user, Event.CODE_REVIEWED, scan_id=scan_id, review_status=body.review_status.value)
    db.commit()
    return scan_list(db, select(QrScan).where(QrScan.scan_id == scan_id), 1, 0)["items"][0]
