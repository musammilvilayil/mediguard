from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.auth.dependencies import require_roles
from app.auth.hashing import hash_password
from app.database.connection import get_db
from app.errors import ApiError
from app.models import (
    ApprovalStatus,
    FlaggedReport,
    ReviewStatus,
    Role,
    User,
    Verification,
    VerificationDetail,
)
from app.notifications.messages import notify_about_approval
from app.routes import (
    admin_imports,
    admin_manufacturers,
    admin_medicines,
    admin_records,
    admin_reviews,
)
from app.routes.auth import save_new_user
from app.schemas.analytics import Usage
from app.schemas.core import (
    AdminReport,
    AdminReportList,
    AdminStats,
    ReviewRequest,
    StaffRequest,
    UserChange,
    UserList,
    UserOut,
)
from app.services import expert_review
from app.services.analytics import usage
from app.services.audit import Event, record
from app.services.statistics import admin_statistics

# The role check is on the router, so a new admin route cannot be added without it.
router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_roles(Role.ADMIN))]
)
router.include_router(admin_medicines.router)
router.include_router(admin_manufacturers.router)
router.include_router(admin_records.router)
router.include_router(admin_imports.router)
router.include_router(admin_reviews.router)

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
    is_active: bool | None = None,
    approval_status: ApprovalStatus | None = None,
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
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    if approval_status:
        query = query.where(User.approval_status == approval_status)
    return {
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "items": db.scalars(query.order_by(User.user_id).limit(limit).offset(offset)).all(),
    }


@router.post("/users", status_code=201, response_model=UserOut)
def add_staff(body: StaffRequest, admin: Admin, db: Db) -> User:
    """Creates an approved clinician or an admin. They can change the password."""
    user = User(**body.model_dump(exclude={"password"}), password_hash=hash_password(body.password))
    save_new_user(db, user, actor=admin, event=Event.USER_CREATED)
    if _can_review(user) and expert_review.hand_out(db):
        db.commit()
        db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def change_user(user_id: int, body: UserChange, admin: Admin, db: Db) -> User:
    """Approves a professional, changes details or the role, or switches the account off and on.
    Accounts are not deleted: their checks stay."""
    if user_id == admin.user_id:
        # Otherwise the last admin could lock everyone out of these pages.
        raise ApiError(409, "own_role", "You cannot change your own account. Ask another admin.")
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "user_not_found", "There is no such user.")
    could_review = _can_review(user)
    if body.role is not None and body.role is not user.role:
        record(
            db,
            admin,
            Event.USER_ROLE_CHANGED,
            user_id=user_id,
            before=user.role.value,
            after=body.role.value,
        )
        user.role = body.role
        if body.role is not Role.HEALTHCARE_PROFESSIONAL:
            user.approval_status = ApprovalStatus.APPROVED  # only professionals need one
    if body.approval_status and body.approval_status is not user.approval_status:
        if user.role is not Role.HEALTHCARE_PROFESSIONAL:
            raise ApiError(409, "not_a_professional", "Only clinicians need an approval.")
        user.approval_status = body.approval_status
        approved = body.approval_status is ApprovalStatus.APPROVED
        if body.approval_status is not ApprovalStatus.PENDING:
            event = Event.PROFESSIONAL_APPROVED if approved else Event.PROFESSIONAL_REJECTED
            record(db, admin, event, user_id=user_id)
            notify_about_approval(db, user, approved)
    details = body.model_dump(
        include={"full_name", "phone", "designation", "organisation", "registration_number"},
        exclude_unset=True,
    )
    if body.full_name is None:
        details.pop("full_name", None)
    if details:
        for name, value in details.items():
            setattr(user, name, value)
        record(db, admin, Event.USER_CHANGED, user_id=user_id)
    if body.is_active is not None and body.is_active is not user.is_active:
        event = Event.USER_ENABLED if body.is_active else Event.USER_DISABLED
        record(db, admin, event, user_id=user_id)
        user.is_active = body.is_active
    db.flush()
    if could_review and not _can_review(user):
        expert_review.take_back(db, user)
    elif _can_review(user) and not could_review:
        expert_review.hand_out(db)
    db.commit()
    db.refresh(user)
    return user


def _can_review(user: User) -> bool:
    return user.role is Role.HEALTHCARE_PROFESSIONAL and user.is_active and user.is_approved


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
    record(
        db,
        admin,
        Event.REPORT_REVIEWED,
        report_id=report_id,
        verification_id=report.verification_id,
        review_status=body.review_status.value,
    )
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
            reviewer.full_name.label("reviewer_name"),
        )
        .join(Verification, Verification.verification_id == FlaggedReport.verification_id)
        .join(
            VerificationDetail, VerificationDetail.verification_id == Verification.verification_id
        )
        .outerjoin(reporter, reporter.user_id == FlaggedReport.reported_by)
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
        "reporter_role": report.reporter_role,
        **{name: value for name, value in row._mapping.items() if name != "FlaggedReport"},
    }


# --- Statistics --------------------------------------------------------------------


@router.get("/stats", response_model=AdminStats)
def stats(admin: Admin, db: Db, days: Annotated[int, Query(ge=7, le=365)] = 30) -> dict:
    return admin_statistics(db, days, admin)


@router.get("/analytics", response_model=Usage)
def analytics(db: Db, days: Annotated[int, Query(ge=7, le=365)] = 30) -> dict:
    """How much each part of the application was used."""
    return usage(db, days)


@router.get("/attention", response_model=dict[str, int])
def attention(db: Db) -> dict[str, int]:
    """How many records are out of date, by kind: {"prices:expired": 3, …}."""
    return admin_records.needs_attention(db)
