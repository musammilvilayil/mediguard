from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.auth.dependencies import require_roles
from app.database.connection import get_db
from app.database.models import (
    FlaggedReport,
    ReviewStatus,
    Role,
    User,
    Verification,
    VerificationDetail,
)
from app.database.schemas import (
    AdminReport,
    AdminReportList,
    AdminStats,
    ReviewRequest,
    RoleRequest,
    UserList,
    UserOut,
)
from app.errors import ApiError
from app.routes import admin_medicines
from app.services.statistics import admin_statistics

# The role check is on the router, so a new admin route cannot be added without it.
router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_roles(Role.ADMIN))]
)
router.include_router(admin_medicines.router)

Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_roles(Role.ADMIN))]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


# --- Users -----------------------------------------------------------------------


@router.get("/users", response_model=UserList)
def list_users(
    db: Db,
    q: Annotated[str | None, Query(max_length=100, description="Name or email")] = None,
    role: Role | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict:
    query = select(User)
    if q and q.strip():
        query = query.where(
            or_(
                User.full_name.icontains(q.strip(), autoescape=True),
                User.email.icontains(q.strip(), autoescape=True),
            )
        )
    if role:
        query = query.where(User.role == role)
    return {
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "items": db.scalars(query.order_by(User.user_id).limit(limit).offset(offset)).all(),
    }


@router.patch("/users/{user_id}", response_model=UserOut)
def change_role(user_id: int, body: RoleRequest, admin: Admin, db: Db) -> User:
    if user_id == admin.user_id:
        # Otherwise the last admin could lock everyone out of these pages.
        raise ApiError(409, "own_role", "You cannot change your own role. Ask another admin.")
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "user_not_found", "There is no such user.")
    user.role = body.role
    db.commit()
    db.refresh(user)
    return user


# --- Reports ---------------------------------------------------------------------


@router.get("/reports", response_model=AdminReportList)
def list_reports(
    db: Db, review_status: ReviewStatus | None = None, limit: Limit = 20, offset: Offset = 0
) -> dict:
    """Oldest first, so the longest wait is at the top."""
    query = _reports_query()
    if review_status:
        query = query.where(FlaggedReport.review_status == review_status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(FlaggedReport.report_id).limit(limit).offset(offset)).all()
    return {"total": total, "items": [_admin_report(row) for row in rows]}


@router.patch("/reports/{report_id}", response_model=AdminReport)
def review_report(report_id: int, body: ReviewRequest, admin: Admin, db: Db) -> dict:
    """Records who decided, what, why and when."""
    report = db.get(FlaggedReport, report_id)
    if report is None:
        raise ApiError(404, "report_not_found", "There is no such report.")
    report.review_status = body.review_status
    if body.admin_remarks is not None:
        report.admin_remarks = body.admin_remarks or None
    report.reviewed_by = admin.user_id
    report.reviewed_at = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    db.commit()
    return _admin_report(
        db.execute(_reports_query().where(FlaggedReport.report_id == report_id)).one()
    )


def _reports_query():
    reporter, reviewer = aliased(User), aliased(User)
    return (
        select(
            FlaggedReport,
            Verification.verification_status,
            VerificationDetail.ocr_medicine_name,
            VerificationDetail.ocr_batch_number,
            reporter.full_name.label("reporter_name"),
            reporter.role.label("reporter_role"),
            reviewer.full_name.label("reviewer_name"),
        )
        .join(Verification, Verification.verification_id == FlaggedReport.verification_id)
        .join(
            VerificationDetail, VerificationDetail.verification_id == Verification.verification_id
        )
        .join(reporter, reporter.user_id == FlaggedReport.reported_by)
        .outerjoin(reviewer, reviewer.user_id == FlaggedReport.reviewed_by)
    )


def _admin_report(row) -> dict:
    report, *_ = row
    return {
        "report_id": report.report_id,
        "verification_id": report.verification_id,
        "report_reason": report.report_reason,
        "review_status": report.review_status,
        "admin_remarks": report.admin_remarks,
        "reported_at": report.reported_at,
        "reviewed_at": report.reviewed_at,
        "reviewed_by": report.reviewed_by,
        **{name: value for name, value in row._mapping.items() if name != "FlaggedReport"},
    }


# --- Statistics --------------------------------------------------------------------


@router.get("/stats", response_model=AdminStats)
def stats(db: Db, days: Annotated[int, Query(ge=7, le=365)] = 30) -> dict:
    return admin_statistics(db, days)
