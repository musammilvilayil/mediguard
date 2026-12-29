"""Runs one check, from uploaded bytes to a saved result.

preview_photo      reads the photo and saves nothing, so that the form can be filled in
run_verification   reads the photo, applies what was corrected in the form, compares,
                   decides and saves
"""

import hashlib
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime

import cv2
import numpy as np
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import User, Verification
from app.errors import ApiError
from app.middleware import without_text
from app.services import classifier, detection, edits, findings, gemini, matching, ocr
from app.services.decision import Doubts, decide, is_expired
from app.services.detection import Box, DetectionResult
from app.services.identify import identify, with_note
from app.services.ingredients import printed_ingredients
from app.services.parsing import Field, OcrResult
from app.services.qr import QrResult, read_qr
from app.services.quality import assess_quality
from app.services.record import Evidence, Outcome, new_verification
from app.services.storage import delete_image, save_image
from app.services.uploads import PreparedImage, prepare_upload

logger = logging.getLogger("mediguard")
Report = Callable[[str], None]
# Reading a photo uses every processor core, and the models are not safe to share between
# threads, so photos are checked one at a time.
_turn = threading.Lock()
# Opening a large photo takes much memory. One that was read before does not wait for its turn.
_opening = threading.Lock()


def _nobody(_step: str) -> None:
    pass


def run_verification(
    db: Session,
    user: User | None,
    data: bytes,
    settings: Settings,
    report: Report = _nobody,
    typed: dict[str, str] | None = None,
) -> Verification:
    """`report` is told the name of each step as it starts. `typed` holds the form's details."""
    for name, text in (typed or {}).items():
        edits.typed_field(name, text)  # refuses a date that is none, before any work is done
    image, reading = _read(db, data, settings, report)
    evidence, timings = replace(reading.evidence), dict(reading.timings)
    outcome = assess(db, evidence, settings, timings, report, typed)
    return _save(db, user, image, evidence, outcome, timings, settings)


def assess(
    db: Session,
    evidence: Evidence,
    settings: Settings,
    timings: dict[str, int],
    report: Report = _nobody,
    typed: dict[str, str] | None = None,
) -> Outcome:
    """Compares and decides. Puts the corrected text and the comparison into `evidence`."""
    edited: dict[str, str | None] = {}
    against: tuple[str, ...] = ()
    if evidence.text:
        report("matching")
        with _step("matching", timings):
            read = evidence.text
            before = matching.match_package(db, read, settings)
            read = edits.settle_name(read, before)
            evidence.text, edited = edits.apply(read, typed or {}, settings)
            evidence.match, against = edits.match_with_edits(
                db, read, evidence.text, before, edited, settings
            )
            evidence.medicine = identify(db, evidence.text, evidence.match, settings)
            evidence.match = with_note(evidence.match, evidence.medicine)
            evidence.ingredients = printed_ingredients(
                db, evidence.text, evidence.medicine, settings
            )
    today = datetime.now(UTC).date()
    doubts = _doubts(evidence, against, settings)
    return Outcome(
        decision=decide(
            evidence.quality,
            evidence.detection,
            evidence.match,
            evidence.cnn,
            settings,
            today,
            doubts,
        ),
        findings=findings.collect(
            quality=evidence.quality,
            detection=evidence.detection,
            text=evidence.text,
            qr=evidence.qr,
            match=evidence.match,
            cnn=evidence.cnn,
            doubts=doubts,
            edited=edited,
            settings=settings,
            today=today,
        ),
        confidence=findings.confidence(evidence.quality, evidence.match),
        expired=is_expired(evidence.match, _clear_expiry(evidence.text, settings), today),
        edited=edited,
    )


def preview_photo(
    db: Session, data: bytes, settings: Settings, report: Report = _nobody
) -> Evidence:
    """What the photo says. The final check of the same photo does not read it again."""
    _, reading = _read(db, data, settings, report, remember=True)
    evidence = replace(reading.evidence)
    if evidence.text:
        with _step("matching", {}):
            before = matching.match_package(db, evidence.text, settings)
        evidence.text = edits.settle_name(evidence.text, before)
    return evidence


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


# --- Photos that were read a moment ago ------------------------------------------------


@dataclass
class Reading:
    evidence: Evidence
    timings: dict[str, int]
    at: float = field(default_factory=time.monotonic)


_KEEP_SECONDS, _KEEP_READINGS = 10 * 60, 8
_recent: OrderedDict[str, Reading] = OrderedDict()
_recent_lock = threading.Lock()


def forget_readings() -> None:
    with _recent_lock:
        _recent.clear()


def _fingerprint(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _recall(key: str) -> Reading | None:
    """Only somebody who sends the very same file gets its reading."""
    with _recent_lock:
        for old in [k for k, r in _recent.items() if time.monotonic() - r.at > _KEEP_SECONDS]:
            del _recent[old]
        return _recent.get(key)


# --- Reading one photo --------------------------------------------------------------------


def _read(
    db: Session, data: bytes, settings: Settings, report: Report, *, remember: bool = False
) -> tuple[PreparedImage, Reading]:
    # Ends the transaction that loaded the user, so waiting uploads do not hold connections.
    db.commit()
    timings: dict[str, int] = {}
    key = _fingerprint(data)
    if known := _recall(key):
        with _opening:
            return prepare_upload(data, settings), known
    with _one_at_a_time(settings):
        with _timed("prepare", timings):
            image = prepare_upload(data, settings)
        started = time.monotonic()
        evidence, asked = gather_evidence(image, settings, timings, report)
    if asked:
        # Outside the turn, so that a slow answer from Gemini does not hold up other photos.
        report("opinion")
        with _timed("opinion", timings):
            left = settings.gemini_timeout_seconds - (time.monotonic() - started)
            evidence.opinion = gemini.finish(asked, max(1, left))
        if evidence.text:
            evidence.text = gemini.fill_in(evidence.text, evidence.opinion, settings)
    reading = Reading(evidence, timings)
    if remember:
        with _recent_lock:
            _recent[key] = reading
            while len(_recent) > _KEEP_READINGS:
                _recent.popitem(last=False)
    return image, reading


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


@contextmanager
def _step(name: str, timings: dict[str, int]) -> Iterator[None]:
    """A model that is not installed is skipped. One that breaks stops the check, openly."""
    try:
        with _timed(name, timings):
            yield
    except (SQLAlchemyError, ApiError):
        raise  # a database problem has its own answer
    except Exception as exc:
        logger.error("The %s step failed: %s", name, without_text(exc))
        raise ApiError(
            503,
            "analysis_unavailable",
            "The photo could not be analysed because part of the service failed. "
            "Nothing was verified. Try again in a moment.",
            retryable=True,
        ) from None


def gather_evidence(
    image: PreparedImage, settings: Settings, timings: dict[str, int], report: Report = _nobody
):
    """(evidence without the comparison, Gemini's pending answer or None)."""
    pixels = image.pixels
    report("quality")
    with _step("quality", timings):
        size = (image.original_width, image.original_height)
        quality = assess_quality(pixels, settings, original_size=size)
        evidence = Evidence(quality, size=(pixels.shape[1], pixels.shape[0]))
    if not evidence.quality.usable:
        if gemini.is_configured(settings):
            evidence.opinion = gemini.SKIPPED
        return evidence, None

    report("detection")
    with _step("detection", timings):
        evidence.detection = detection.detect_package(pixels, settings)
    if evidence.detection.rules_out_a_package:
        if gemini.is_configured(settings):
            evidence.opinion = gemini.SKIPPED
        return evidence, None
    asked = gemini.start(image.picture, settings)

    with _step("qr", timings):
        evidence.qr = read_qr(pixels)
    report("ocr")
    with _step("ocr", timings):
        evidence.text = _with_qr(_read_text(pixels, evidence.detection, settings), evidence.qr)
    report("cnn")
    with _step("cnn", timings):
        evidence.cnn = classifier.classify(_package_view(pixels, evidence.detection), settings)
    return evidence, asked


def _with_qr(text: OcrResult, qr: QrResult) -> OcrResult:
    """The QR code's batch number is only used when none is printed clearly with a label."""
    own = text.batch_number
    if not qr.batch_value or (own and own.labelled):
        return text
    return replace(text, batch_number=Field(qr.batch, qr.batch_value, 1.0, source="qr"))


def _package_view(pixels: np.ndarray, found: DetectionResult) -> np.ndarray:
    area = _package_area(pixels, found)
    return area.crop(pixels) if area else pixels


def _package_area(pixels: np.ndarray, found: DetectionResult) -> Box | None:
    height, width = pixels.shape[:2]
    return found.package.padded(0.04, width, height) if found.package else None


def _read_text(pixels: np.ndarray, found: DetectionResult, settings: Settings) -> OcrResult:
    """Reads the whole photo, then looks again only while something important is missing.

    First for stamped print, which often runs along the edge of a strip, turned and level.
    Then closer: the package area, enlarged and with more contrast, which helps with small or
    faint print.
    """
    text = ocr.read_photo(pixels, settings)
    if _is_enough(text):
        return text
    for turned in (True, False):
        text = _completed(text, ocr.read_stamp(pixels, settings, turned=turned))
        if _is_enough(text):
            return text
    area = _package_area(pixels, found)
    closer, scale = _enhance(_package_view(pixels, found))
    origin = (area.left, area.top) if area else (0, 0)
    return _completed(text, ocr.read_package(closer, settings, origin=origin, scale=scale))


def _is_enough(text: OcrResult) -> bool:
    return not text.available or (_labelled(text.batch_number) and _labelled(text.expiry_date))


def _completed(first: OcrResult, second: OcrResult) -> OcrResult:
    names = ("batch_number", "manufacturing_date", "expiry_date", "composition", "manufacturer")
    better = {
        name: getattr(second, name)
        for name in names
        # Print next to its label is worth more than a guess from the first look.
        if not _labelled(getattr(first, name))
        and (getattr(first, name) is None or _labelled(getattr(second, name)))
    }
    if not first.lines:
        better |= {"lines": second.lines, "medicine_name": second.medicine_name}
    return replace(first, **better)


def _labelled(found) -> bool:
    return found is not None and found.labelled


def _enhance(pixels: np.ndarray) -> tuple[np.ndarray, float]:
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    scale = min(2.0, 2400 / max(gray.shape))
    if scale > 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    clearer = cv2.createCLAHE(clipLimit=3, tileGridSize=(8, 8)).apply(gray)
    return cv2.cvtColor(clearer, cv2.COLOR_GRAY2RGB), max(1.0, scale)


# --- Deciding and saving ----------------------------------------------------------------------


def _clear_expiry(text: OcrResult | None, settings: Settings) -> date | None:
    found = text.expiry_date if text else None
    return found.value if found and found.confidence >= settings.ocr_min_confidence else None


def _doubts(evidence: Evidence, against: tuple[str, ...], settings: Settings) -> Doubts:
    text, qr = evidence.text, evidence.qr
    if text is None:
        return Doubts()
    dates = (text.manufacturing_date, text.expiry_date)
    sure = all(
        day and matching.is_certain(day) and day.confidence >= settings.ocr_min_confidence
        for day in dates
    )
    batch = text.batch_number
    other = (
        qr.batch
        if batch and qr.batch_value and not matching.same_batch_shape(batch.value, qr.batch_value)
        else None
    )
    return Doubts(
        dates_contradict=sure and dates[1].value < dates[0].value,
        other_batch_in_qr=other,
        edited_against_photo=against,
        ai_suspicion=evidence.opinion.suspicion,
    )


def _save(
    db: Session,
    user: User | None,
    image: PreparedImage,
    evidence: Evidence,
    outcome: Outcome,
    timings: dict[str, int],
    settings: Settings,
) -> Verification:
    image_path = save_image(image, settings)
    try:
        verification = new_verification(
            user, image, image_path, evidence, outcome, timings, settings
        )
        db.add(verification)
        db.commit()
    except Exception:
        db.rollback()
        delete_image(image_path, settings)
        raise
    db.refresh(verification)
    return verification
