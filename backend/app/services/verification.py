"""Runs one verification, from uploaded bytes to a saved result."""

import json
import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime

import cv2
import numpy as np
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import User, Verification, VerificationDetail
from app.errors import ApiError
from app.middleware import without_text
from app.services import classifier, detection, matching, ocr
from app.services.classifier import ClassifierResult
from app.services.decision import Decision, decide
from app.services.detection import Box, DetectionResult
from app.services.matching import MatchResult
from app.services.ocr import OcrResult
from app.services.quality import QualityReport, assess_quality
from app.services.storage import delete_image, save_image
from app.services.uploads import PreparedImage, prepare_upload

logger = logging.getLogger("mediguard")
ANALYSIS_VERSION = 2
# Reading a photo uses every processor core, and the models are not safe to share between
# threads, so photos are checked one at a time.
_turn = threading.Lock()
_MAX_STORED_LINES, _MAX_LINE_LENGTH = 60, 120


@dataclass
class Evidence:
    quality: QualityReport
    detection: DetectionResult | None = None
    text: OcrResult | None = None
    match: MatchResult | None = None
    cnn: ClassifierResult = classifier.UNAVAILABLE


def run_verification(
    db: Session,
    user: User,
    data: bytes,
    settings: Settings,
    report: Callable[[str], None] = lambda _step: None,
) -> Verification:
    """`report` is told the name of each step as it starts."""
    timings: dict[str, int] = {}
    # Ends the transaction that loaded the user, so waiting uploads do not hold connections.
    db.commit()
    with _one_at_a_time(settings):
        with _timed("prepare", timings):
            image = prepare_upload(data, settings)
        evidence = _gather_evidence(db, image, settings, timings, report)
    decision = decide(
        evidence.quality,
        evidence.detection,
        evidence.match,
        evidence.cnn,
        settings,
        datetime.now(UTC).date(),
    )
    return _save(db, user, image, evidence, decision, timings, settings)


def warm_up(settings: Settings) -> None:
    """Loads the models, which takes several seconds, so the first visitor does not wait."""
    blank = np.full((320, 320, 3), 200, np.uint8)
    try:
        with _turn:
            detection.detect_package(blank, settings)
            ocr.read_package(blank, settings)
            classifier.classify(blank, settings)
        logger.info("Models are loaded.")
    except Exception as exc:
        logger.error("Loading the models failed: %s", type(exc).__name__)


@contextmanager
def _one_at_a_time(settings: Settings) -> Iterator[None]:
    if not _turn.acquire(timeout=settings.processing_wait_seconds):
        raise ApiError(
            503,
            "busy",
            "Many photos are being checked right now. Try again in a minute.",
            retryable=True,
        )
    try:
        yield
    finally:
        _turn.release()


@contextmanager
def _timed(step: str, timings: dict[str, int]) -> Iterator[None]:
    started = time.perf_counter()
    yield
    timings[step] = round((time.perf_counter() - started) * 1000)


def _gather_evidence(
    db: Session,
    image: PreparedImage,
    settings: Settings,
    timings: dict[str, int],
    report: Callable[[str], None],
) -> Evidence:
    """A model that is not installed is skipped. A model that breaks stops the check."""
    step = "quality"
    try:
        pixels = image.pixels
        report(step)
        with _timed(step, timings):
            size = (image.original_width, image.original_height)
            evidence = Evidence(assess_quality(pixels, settings, original_size=size))
        if not evidence.quality.usable:
            return evidence

        step = "detection"
        report(step)
        with _timed(step, timings):
            evidence.detection = detection.detect_package(pixels, settings)
        if evidence.detection.rules_out_a_package:
            return evidence

        step = "ocr"
        report(step)
        with _timed(step, timings):
            evidence.text = _read_text(pixels, evidence.detection, settings)
        step = "cnn"
        report(step)
        with _timed(step, timings):
            evidence.cnn = classifier.classify(_package_view(pixels, evidence.detection), settings)
        step = "matching"
        report(step)
        with _timed(step, timings):
            evidence.match = matching.match_package(db, evidence.text, settings)
    except SQLAlchemyError:
        raise  # answered as a database problem
    except Exception as exc:
        logger.error("The %s step failed: %s", step, without_text(exc))
        raise ApiError(
            503,
            "analysis_unavailable",
            "The photo could not be analysed because part of the service failed. "
            "Nothing was verified. Try again in a moment.",
            retryable=True,
        ) from None
    return evidence


def _package_view(pixels: np.ndarray, found: DetectionResult) -> np.ndarray:
    area = _package_area(pixels, found)
    return area.crop(pixels) if area else pixels


def _package_area(pixels: np.ndarray, found: DetectionResult) -> Box | None:
    height, width = pixels.shape[:2]
    return found.package.padded(0.04, width, height) if found.package else None


def _read_text(pixels: np.ndarray, found: DetectionResult, settings: Settings) -> OcrResult:
    """Reads the whole photo, then looks closer only if something important is missing.

    The closer look is the package area, enlarged and with more contrast, which helps with
    small or faint batch strips.
    """
    first = ocr.read_package(pixels, settings)
    if first.batch_number and first.expiry_date:
        return first
    area = _package_area(pixels, found)
    closer, scale = _enhance(_package_view(pixels, found))
    origin = (area.left, area.top) if area else (0, 0)
    second = ocr.read_package(closer, settings, origin=origin, scale=scale)
    return replace(
        first,
        lines=first.lines or second.lines,
        batch_number=first.batch_number or second.batch_number,
        manufacturing_date=first.manufacturing_date or second.manufacturing_date,
        expiry_date=first.expiry_date or second.expiry_date,
    )


def _enhance(pixels: np.ndarray) -> tuple[np.ndarray, float]:
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    scale = min(2.0, 2400 / max(gray.shape))
    if scale > 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    clearer = cv2.createCLAHE(clipLimit=3, tileGridSize=(8, 8)).apply(gray)
    return cv2.cvtColor(clearer, cv2.COLOR_GRAY2RGB), max(1.0, scale)


def _save(
    db: Session,
    user: User,
    image: PreparedImage,
    evidence: Evidence,
    decision: Decision,
    timings: dict[str, int],
    settings: Settings,
) -> Verification:
    text, match, cnn = evidence.text, evidence.match, evidence.cnn
    verification = Verification(
        user_id=user.user_id,
        batch_id=match.batch.batch_id if match and match.batch else None,
        image_path=save_image(image, settings),
        verification_status=decision.status,
        details=VerificationDetail(
            ocr_medicine_name=match.name_read[:150] if match and match.name_read else None,
            ocr_batch_number=text.batch_number.raw[:100] if text and text.batch_number else None,
            ocr_manufacturing_date=_date(text, "manufacturing_date"),
            ocr_expiry_date=_date(text, "expiry_date"),
            yolo_detected=bool(evidence.detection and evidence.detection.yolo_detected),
            cnn_score=cnn.score,
            database_match=_database_match(match),
            ai_analysis=json.dumps(_analysis(image, evidence, decision, timings, settings)),
        ),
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


def _date(text: OcrResult | None, name: str):
    found = getattr(text, name) if text else None
    return found.value if found else None


def _database_match(match: MatchResult | None) -> bool | None:
    """True: batch found and nothing differs. False: something differs. None: not known."""
    if match is None:
        return None
    if match.conflicts:
        return False
    return True if match.batch else None


def _fields(image: PreparedImage, text: OcrResult, match: MatchResult) -> list[dict]:
    """The comparison, with where each detail is in the photo as shares of its width and height."""
    height, width = image.pixels.shape[:2]
    name = next((line for line in text.name_candidates if line.text == match.name_read), None)
    areas = {
        "medicine_name": name.part(0, len(name.text)) if name else (),
        **{
            field: getattr(text, field).area if getattr(text, field) else ()
            for field in ("batch_number", "manufacturing_date", "expiry_date")
        },
    }
    return [
        asdict(field)
        | {"area": [[round(x / width, 4), round(y / height, 4)] for x, y in areas[field.field]]}
        for field in match.fields
    ]


def _analysis(
    image: PreparedImage,
    evidence: Evidence,
    decision: Decision,
    timings: dict[str, int],
    settings: Settings,
) -> dict:
    found, text, match, cnn = evidence.detection, evidence.text, evidence.match, evidence.cnn
    read = text.to_dict() if text else None
    if read:
        read["lines"] = [
            {**line, "text": line["text"][:_MAX_LINE_LENGTH]}
            for line in read["lines"][:_MAX_STORED_LINES]
        ]
    skipped = "skipped"
    return {
        "version": ANALYSIS_VERSION,
        "reason": decision.reason,
        "explanation": decision.explanation,
        "warnings": list(decision.warnings),
        "steps": {
            "quality": "passed" if evidence.quality.usable else "failed",
            "detection": _detection_step(found) if found else skipped,
            "ocr": ("done" if text.lines else "no_text") if text else skipped,
            "cnn": skipped if match is None else ("done" if cnn.available else "not_available"),
            "matching": "done" if match else skipped,
        },
        "quality": evidence.quality.to_dict(),
        "fields": _fields(image, text, match) if match else [],
        "detection": asdict(found) if found else None,
        "ocr": {"engine": settings.ocr_engine, **read} if read else None,
        "cnn": asdict(cnn),
        "timings_ms": timings,
    }


def _detection_step(found: DetectionResult) -> str:
    if found.method == "custom":
        return "found" if found.package else "nothing_found"
    return "not_available"  # the trained package model is missing; a fallback was used
