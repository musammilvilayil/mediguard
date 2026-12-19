"""Counts for the dashboards. All days are UTC."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import (
    FlaggedReport,
    Medicine,
    MedicineBatch,
    ReviewStatus,
    Role,
    User,
    Verification,
    VerificationDetail,
    VerificationStatus,
)


def verification_statistics(db: Session, days: int) -> dict:
    """Totals and the daily trend for the last `days` days, today included."""
    today = datetime.now(UTC).date()
    first = today - timedelta(days=days - 1)
    recent = Verification.verification_date >= datetime.combine(first, time.min)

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
    return {
        "days": days,
        "total": sum(by_status.values()),
        "by_status": by_status,
        "daily": [{"day": key, **counts} for key, counts in daily.items()],
        "top_suspicious": [{"medicine_name": key, "count": count} for key, count in suspicious],
    }


def admin_statistics(db: Session, days: int) -> dict:
    roles = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    reports = dict(
        db.execute(
            select(FlaggedReport.review_status, func.count()).group_by(FlaggedReport.review_status)
        ).all()
    )
    return {
        "verifications": verification_statistics(db, days),
        "users_by_role": {role: roles.get(role, 0) for role in Role},
        "reports_by_status": {status: reports.get(status, 0) for status in ReviewStatus},
        "medicines": db.scalar(select(func.count()).select_from(Medicine)),
        "batches": db.scalar(select(func.count()).select_from(MedicineBatch)),
        "activity": _recent_activity(db),
    }


def _recent_activity(db: Session, limit: int = 10) -> list[dict]:
    """The latest checks, reports, reviews and registrations, newest first."""

    def latest(kind: str, when, who, subject) -> list[dict]:
        query = (
            select(when, User.full_name, subject)
            .join(User, User.user_id == who)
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
