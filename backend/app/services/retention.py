"""Deletes photos and the text read from them after RETENTION_DAYS.

The API does this once a day. By hand: docker compose exec backend python -m app.services.retention
The result, its date and its reports stay. A check with an open report is left alone until an
admin has answered it, and one with an expert review is kept: the photo and the report belong to
the answer that the person asked for.
"""

import json
import logging
import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database.connection import get_engine
from app.database.models import (
    ExpertReviewRequest,
    FlaggedReport,
    PriceComparison,
    ReviewStatus,
    Verification,
)
from app.services.audit import Event, record
from app.services.storage import delete_image

logger = logging.getLogger("mediguard")
OPEN = (ReviewStatus.PENDING, ReviewStatus.UNDER_REVIEW)
# image_path may not be NULL. An empty one means that the photo was deleted on schedule.
CLEARED = ""
EXPLANATION = (
    "The photo and everything read from it were deleted on schedule. "
    "Only the result and its date are kept."
)
_BATCH = 200
_reviewed_check = ExpertReviewRequest.verification_id
_REVIEWED = select(_reviewed_check)


def is_cleared(verification: Verification) -> bool:
    return verification.image_path == CLEARED


def clear_date(db: Session, verification: Verification, settings: Settings) -> datetime | None:
    """When this check's photo and text are deleted, or None if they are not."""
    if not settings.retention_days or is_cleared(verification):
        return None
    if db.scalar(_REVIEWED.where(_reviewed_check == verification.verification_id)):
        return None
    return verification.verification_date + timedelta(days=settings.retention_days)


def clear_old_checks(db: Session, settings: Settings, now: datetime | None = None) -> int:
    """Returns how many checks were cleared."""
    if not settings.retention_days:
        return 0
    before = (now or datetime.now(UTC)).replace(tzinfo=None) - timedelta(
        days=settings.retention_days
    )
    in_review = select(FlaggedReport.verification_id).where(FlaggedReport.review_status.in_(OPEN))
    old = (
        select(Verification)
        .options(joinedload(Verification.details))
        .where(
            Verification.verification_date < before,
            Verification.image_path != CLEARED,
            Verification.verification_id.not_in(in_review),
            Verification.verification_id.not_in(_REVIEWED),
        )
        .order_by(Verification.verification_id)
        .limit(_BATCH)
    )
    cleared, last = 0, 0
    while found := db.scalars(old.where(Verification.verification_id > last)).all():
        last, before_these = found[-1].verification_id, cleared
        for verification in found:
            # The photo goes first. If it cannot be deleted, the check is tried again tomorrow.
            if delete_image(verification.image_path, settings):
                _clear(verification)
                db.execute(
                    update(PriceComparison)
                    .where(PriceComparison.verification_id == verification.verification_id)
                    .values(medicine_id=None)
                )
                cleared += 1
        if cleared > before_these:
            record(db, None, Event.OLD_CHECKS_CLEARED, count=cleared - before_these)
        db.commit()
    return cleared


def _clear(verification: Verification) -> None:
    details = verification.details
    analysis = json.loads(details.ai_analysis)
    verification.image_path = CLEARED
    verification.batch_id = None
    verification.medicine_id = None
    details.ocr_medicine_name = None
    details.ocr_batch_number = None
    details.ocr_manufacturing_date = None
    details.ocr_expiry_date = None
    details.ocr_composition = None
    details.ocr_manufacturer = None
    details.qr_payload = None
    details.findings.clear()
    if details.fields_edited_by_user:  # which ones were changed is kept, not what they said
        details.fields_edited_by_user = dict.fromkeys(details.fields_edited_by_user)
    for field in [
        *analysis["fields"],
        *analysis.get("other_fields", []),
    ]:  # which details differed is kept for the statistics
        field.update(read=None, reference=None, note="", area=[])
    analysis.update(explanation=EXPLANATION, warnings=[], detection=None, ocr=None)
    for name in ("qr", "opinion", "ingredients"):
        analysis.pop(name, None)
    details.ai_analysis = json.dumps(analysis)


def clear_daily(settings: Settings, stop: threading.Event) -> None:
    """Runs in the background for as long as the API does."""
    wait = 60.0  # lets the start finish first
    while not stop.wait(wait):
        wait = 24 * 60 * 60
        try:
            run(settings)
        except Exception as exc:
            logger.error("Clearing old checks failed: %s", type(exc).__name__)
            wait = 60 * 60


def run(settings: Settings) -> None:
    with Session(get_engine()) as db:
        count = clear_old_checks(db, settings)
    logger.info(
        "Photos and text deleted from %d checks, after %d days.", count, settings.retention_days
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run(get_settings())
