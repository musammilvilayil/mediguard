"""What was used how much, for the admins. Counts only: no names, searches or photos."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import (
    AuditEvent,
    DataSyncLog,
    ExpertReviewRequest,
    ExpertReviewStatus,
    PriceComparison,
    QrScan,
    ScanStatus,
    User,
    Verification,
    VerificationStatus,
)
from app.services.audit import Event
from app.services.expert_reviews import counts

SERIES = ("verifications", "qr_scans", "medicine_searches", "price_comparisons", "expert_reviews")
# What changed the records, by kind of change.
_CHANGES = {
    "added": ("medicine_added", "batch_added", "manufacturer_added", "record_added"),
    "changed": ("medicine_changed", "batch_changed", "manufacturer_changed", "record_changed"),
    "deleted": ("medicine_deleted", "batch_deleted", "manufacturer_deleted", "record_deleted"),
    "imported": ("data_imported",),
}


def usage(db: Session, days: int) -> dict:
    """The last `days` days, today included. All days are UTC."""
    today = datetime.now(UTC).date()
    first = today - timedelta(days=days - 1)
    since = datetime.combine(first, time.min)
    searched = AuditEvent.event_type == Event.MEDICINES_SEARCHED.value
    sources = {
        "verifications": (Verification.verification_date, ()),
        "qr_scans": (QrScan.scanned_at, ()),
        "medicine_searches": (AuditEvent.created_at, (searched,)),
        "price_comparisons": (PriceComparison.compared_at, ()),
        "expert_reviews": (ExpertReviewRequest.submitted_at, ()),
    }
    daily = {first + timedelta(days=i): dict.fromkeys(SERIES, 0) for i in range(days)}
    for name, (when, conditions) in sources.items():
        day = func.date(when)
        rows = db.execute(select(day, func.count()).where(when >= since, *conditions).group_by(day))
        for found, number in rows:
            key = found if isinstance(found, date) else date.fromisoformat(found)
            if key in daily:  # at midnight one can already belong to tomorrow
                daily[key][name] = number

    events = dict(
        db.execute(
            select(AuditEvent.event_type, func.count())
            .where(AuditEvent.created_at >= since)
            .group_by(AuditEvent.event_type)
        ).all()
    )
    return {
        "days": days,
        "totals": {name: sum(day[name] for day in daily.values()) for name in SERIES},
        "daily": [{"day": day, **numbers} for day, numbers in daily.items()],
        "verification_results": _by(
            db, Verification.verification_status, VerificationStatus,
            Verification.verification_date >= since,
        ),
        "scan_results": _by(db, QrScan.scan_status, ScanStatus, QrScan.scanned_at >= since),
        "searches": _searches(db, since),
        "reviews": counts(db, ExpertReviewRequest.submitted_at >= since),
        "reviews_by_status": _by(
            db, ExpertReviewRequest.status, ExpertReviewStatus,
            ExpertReviewRequest.submitted_at >= since,
        ),
        "median_answer_hours": _answer_time(db, since),
        "users": {
            "signed_in": db.scalar(
                select(func.count(AuditEvent.actor_user_id.distinct())).where(
                    AuditEvent.event_type == Event.SIGNED_IN.value, AuditEvent.created_at >= since
                )
            ),
            "sign_ins": events.get(Event.SIGNED_IN.value, 0),
            "failed_sign_ins": events.get(Event.SIGN_IN_FAILED.value, 0),
            "registered": db.scalar(
                select(func.count()).select_from(User).where(User.created_at >= since)
            ),
        },
        "database_updates": {
            kind: sum(events.get(name, 0) for name in names) for kind, names in _CHANGES.items()
        },
        "last_import": db.scalar(select(func.max(DataSyncLog.created_at))),
    }  # fmt: skip


def _by(db: Session, column, kinds, condition) -> dict[str, int]:
    found = dict(db.execute(select(column, func.count()).where(condition).group_by(column)).all())
    return {kind.value: found.get(kind, 0) for kind in kinds}


def _searches(db: Session, since: datetime) -> dict[str, int]:
    """By section, and how many found nothing: names that may be missing in the records."""
    result = {"general": 0, "rare": 0, "without_result": 0}
    query = select(AuditEvent.event_data).where(
        AuditEvent.event_type == Event.MEDICINES_SEARCHED.value, AuditEvent.created_at >= since
    )
    for data in db.scalars(query.execution_options(yield_per=500)):
        result[data["section"]] += 1
        result["without_result"] += not data["found"]
    return result


def _answer_time(db: Session, since: datetime) -> float | None:
    """The middle one of all waiting times, from the request to the answer, in hours."""
    rows = db.execute(
        select(ExpertReviewRequest.submitted_at, ExpertReviewRequest.responded_at).where(
            ExpertReviewRequest.responded_at >= since
        )
    ).all()
    hours = sorted((answered - asked).total_seconds() / 3600 for asked, answered in rows)
    if not hours:
        return None
    middle = len(hours) // 2
    return round(hours[middle] if len(hours) % 2 else (hours[middle - 1] + hours[middle]) / 2, 1)
