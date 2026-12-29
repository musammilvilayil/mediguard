"""Counts for the dashboards. All days are UTC."""

import json
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.database.models import (
    ApprovalStatus,
    ExpertReviewRequest,
    ExpertReviewStatus,
    FlaggedReport,
    Manufacturer,
    Medicine,
    MedicineBatch,
    QrScan,
    ReviewStatus,
    Role,
    ScanReview,
    User,
    Verification,
    VerificationDetail,
    VerificationStatus,
)

COMPARED = (
    "medicine_name",
    "batch_number",
    "manufacturing_date",
    "expiry_date",
    "composition",
    "manufacturer",
)


def conflicting_fields(analysis: str | None) -> list[str]:
    """The details of a saved check that differ from the record."""
    saved = json.loads(analysis) if analysis else {}
    fields = [*saved.get("fields", []), *saved.get("other_fields", [])]
    return [field["field"] for field in fields if field["status"] == "conflicting"]


def verification_statistics(db: Session, days: int, viewer: User) -> dict:
    """Totals and the daily trend for the last `days` days, today included."""
    today = datetime.now(UTC).date()
    first = today - timedelta(days=days - 1)
    # The upper limit matters at midnight, when a check can arrive that is already tomorrow's.
    recent = and_(
        Verification.verification_date >= datetime.combine(first, time.min),
        Verification.verification_date < datetime.combine(today + timedelta(days=1), time.min),
    )

    day = func.date(Verification.verification_date)
    rows = db.execute(
        select(day, Verification.verification_status, func.count())
        .where(recent)
        .group_by(day, Verification.verification_status)
    ).all()
    daily = {first + timedelta(days=i): dict.fromkeys(VerificationStatus, 0) for i in range(days)}
    for found, status, count in rows:
        daily[found if isinstance(found, date) else date.fromisoformat(found)][status] = count

    by_status = {
        status: sum(counts[status] for counts in daily.values()) for status in VerificationStatus
    }
    name = VerificationDetail.ocr_medicine_name
    suspicious = db.execute(
        select(name, func.count())
        .join(Verification, Verification.verification_id == VerificationDetail.verification_id)
        .where(
            recent,
            Verification.verification_status == VerificationStatus.SUSPICIOUS,
            name.is_not(None),
        )
        .group_by(name)
        .order_by(func.count().desc(), name)
        .limit(5)
    ).all()
    conflicts: Counter[str] = Counter()
    analyses = (
        select(VerificationDetail.ai_analysis)
        .join(Verification, Verification.verification_id == VerificationDetail.verification_id)
        .where(recent, Verification.verification_status == VerificationStatus.SUSPICIOUS)
    )
    for analysis in db.scalars(analyses.execution_options(yield_per=200)):
        conflicts.update(conflicting_fields(analysis))
    return {
        "days": days,
        "total": sum(by_status.values()),
        "by_status": by_status,
        "daily": [{"day": key, **counts} for key, counts in daily.items()],
        "top_suspicious": [{"medicine_name": key, "count": count} for key, count in suspicious],
        # The last two are not always compared, so they are only listed when they differed.
        "conflicts": {f: conflicts[f] for f in COMPARED if f in COMPARED[:4] or conflicts[f]},
        "by_role": _counts(db, Verification.actor_role, Role, recent),
        "mine": _counts(
            db,
            Verification.verification_status,
            VerificationStatus,
            and_(recent, Verification.user_id == viewer.user_id),
        ),
        "waiting": _waiting(db),
    }


def _counts(db: Session, column, kinds, condition) -> dict:
    """How many checks there are of each kind, with a zero for the kinds without any."""
    query = select(column, func.count()).where(condition).group_by(column)
    found = dict(db.execute(query).all())
    return {kind: found.get(kind, 0) for kind in kinds}


def _waiting(db: Session) -> dict[str, int]:
    """Work for an admin, whatever its age: nothing may be forgotten because it is old."""

    def count(*conditions) -> int:
        return db.scalar(select(func.count()).where(*conditions))

    return {
        "unassigned_reviews": count(ExpertReviewRequest.status == ExpertReviewStatus.PENDING),
        "open_reports": count(
            FlaggedReport.review_status.in_([ReviewStatus.PENDING, ReviewStatus.UNDER_REVIEW])
        ),
        "code_reviews": count(
            QrScan.review_status.in_([ScanReview.PENDING, ScanReview.UNDER_REVIEW])
        ),
        "new_professionals": count(User.approval_status == ApprovalStatus.PENDING),
    }


def admin_statistics(db: Session, days: int, admin: User) -> dict:
    roles = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    reports = dict(
        db.execute(
            select(FlaggedReport.review_status, func.count()).group_by(FlaggedReport.review_status)
        ).all()
    )
    return {
        "verifications": verification_statistics(db, days, admin),
        "users_by_role": {role: roles.get(role, 0) for role in Role},
        "reports_by_status": {status: reports.get(status, 0) for status in ReviewStatus},
        "medicines": db.scalar(select(func.count()).select_from(Medicine)),
        "batches": db.scalar(select(func.count()).select_from(MedicineBatch)),
        "manufacturers": db.scalar(select(func.count()).select_from(Manufacturer)),
        "activity": _recent_activity(db),
    }


def _recent_activity(db: Session, limit: int = 10) -> list[dict]:
    """The latest checks, reports, reviews and registrations, newest first."""

    def latest(kind: str, when, who, subject) -> list[dict]:
        query = (
            select(when, User.full_name, subject)
            .outerjoin(User, User.user_id == who)  # nobody, for a check without an account
            .where(when.is_not(None))
            .order_by(when.desc())
            .limit(limit)
        )
        return [
            {"kind": kind, "at": at, "by": name, "subject": value}
            for at, name, value in db.execute(query)
        ]

    events = [
        *latest(
            "check",
            Verification.verification_date,
            Verification.user_id,
            Verification.verification_id,
        ),
        *latest(
            "report",
            FlaggedReport.reported_at,
            FlaggedReport.reported_by,
            FlaggedReport.verification_id,
        ),
        *latest(
            "review",
            FlaggedReport.reviewed_at,
            FlaggedReport.reviewed_by,
            FlaggedReport.verification_id,
        ),
    ]
    newest = select(User).order_by(User.created_at.desc()).limit(limit)
    events += [
        {"kind": "registration", "at": user.created_at, "by": user.full_name, "subject": None}
        for user in db.scalars(newest)
    ]
    return sorted(events, key=lambda event: event["at"], reverse=True)[:limit]
