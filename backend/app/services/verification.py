"""Runs one verification from uploaded bytes to a saved result.

Built so far: receive, prepare, quality check, save. Phases 3 and 4 add detection, text
reading, visual analysis, matching and the decision policy. Until then there is no
evidence to judge, so the only honest answer is UNABLE_TO_VERIFY.
"""

import json

from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import User, Verification, VerificationDetail, VerificationStatus
from app.services.quality import QualityReport, assess_quality
from app.services.storage import delete_image, save_image
from app.services.uploads import prepare_upload

ANALYSIS_VERSION = 1
NOT_AVAILABLE = "not_available"
NO_VERDICT = "This says nothing about the medicine."


def run_verification(db: Session, user: User, data: bytes, settings: Settings) -> Verification:
    image = prepare_upload(data, settings)
    quality = assess_quality(
        image.pixels, settings, original_size=(image.original_width, image.original_height)
    )
    analysis = {
        "version": ANALYSIS_VERSION,
        "explanation": _explain(quality),
        "steps": {
            "quality": "passed" if quality.usable else "failed",
            "detection": NOT_AVAILABLE,
            "ocr": NOT_AVAILABLE,
            "cnn": NOT_AVAILABLE,
            "matching": NOT_AVAILABLE,
        },
        "quality": quality.to_dict(),
    }
    verification = Verification(
        user_id=user.user_id,
        image_path=save_image(image, settings),
        verification_status=VerificationStatus.UNABLE_TO_VERIFY,
        details=VerificationDetail(yolo_detected=False, ai_analysis=json.dumps(analysis)),
    )
    try:
        db.add(verification)
        db.commit()
    except Exception:
        db.rollback()
        delete_image(verification.image_path, settings)
        raise
    db.refresh(verification)
    return verification


def _explain(quality: QualityReport) -> str:
    if not quality.usable:
        problems = " ".join(i.message for i in quality.issues if i.severity == "blocking")
        return (
            f"{problems} Nothing on the package was checked. This says nothing about the medicine."
        )
    return (
        "The photo is clear enough to check, but package detection, text reading and record "
        "matching are not available yet, so nothing was compared. "
        "This says nothing about the medicine."
    )
