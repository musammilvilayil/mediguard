from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import AnyVisitor, CurrentUser
from app.database.connection import get_db
from app.database.models import FlaggedReport, ReviewStatus
from app.database.schemas import MyReportList, ReportBrief, ReportRequest
from app.errors import ApiError
from app.services.access import find_permitted
from app.services.limits import Limits, get_limits

router = APIRouter(prefix="/reports", tags=["reports"])
Db = Annotated[Session, Depends(get_db)]
OPEN = (ReviewStatus.PENDING, ReviewStatus.UNDER_REVIEW)


@router.post("", status_code=201, response_model=ReportBrief)
def flag_verification(
    body: ReportRequest,
    request: Request,
    visitor: AnyVisitor,
    db: Db,
    limits: Annotated[Limits, Depends(get_limits)],
) -> FlaggedReport:
    """Ask an admin to look at a check. The check itself is not changed.

    Consumers can do this for their own checks, also without an account (X-Check-Pass).
    Pharmacists and healthcare professionals can do it for anyone's suspicious check.
    """
    user_id = visitor.user.user_id if visitor.user else None
    if user_id is None:
        limits.before_anonymous_report(request)
    verification = find_permitted(db, visitor, body.verification_id)
    already_open = db.scalar(
        select(FlaggedReport.report_id).where(
            FlaggedReport.verification_id == verification.verification_id,
            FlaggedReport.reported_by.is_(None)
            if user_id is None
            else FlaggedReport.reported_by == user_id,
            FlaggedReport.review_status.in_(OPEN),
        )
    )
    if already_open:
        raise ApiError(409, "already_flagged", "You already flagged this check. It is in review.")
    report = FlaggedReport(
        verification_id=verification.verification_id,
        reported_by=user_id,
        reporter_role=visitor.role,
        report_reason=body.report_reason,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("", response_model=MyReportList)
def my_reports(
    user: CurrentUser,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """The reports you made, newest first, with the admin's answer."""
    query = select(FlaggedReport).where(FlaggedReport.reported_by == user.user_id)
    newest = query.order_by(FlaggedReport.report_id.desc()).limit(limit).offset(offset)
    return {
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "items": db.scalars(newest).all(),
    }
