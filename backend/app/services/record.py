"""Turns a finished check into database rows. The details that only the result page shows are
kept together as JSON in verification_details.ai_analysis.
"""

import json
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from importlib import metadata

from app.config import Settings
from app.database.models import (
    Medicine,
    Role,
    User,
    Verification,
    VerificationDetail,
    VerificationFinding,
)
from app.services import classifier, gemini
from app.services.classifier import ClassifierResult
from app.services.decision import Decision
from app.services.detection import DetectionResult
from app.services.findings import Finding
from app.services.gemini import Opinion
from app.services.matching import MatchResult
from app.services.parsing import Area, OcrResult
from app.services.qr import QrResult
from app.services.quality import QualityReport
from app.services.uploads import PreparedImage

ANALYSIS_VERSION = 3
_MAX_STORED_LINES, _MAX_LINE_LENGTH = 30, 120


@dataclass
class Evidence:
    """Everything that the models made of one photo. A step that did not run stays empty."""

    quality: QualityReport
    detection: DetectionResult | None = None
    text: OcrResult | None = None
    match: MatchResult | None = None
    medicine: Medicine | None = None  # which one it is, not whether it is genuine
    ingredients: list[str] = field(default_factory=list)  # printed on it, or of that medicine
    cnn: ClassifierResult = classifier.UNAVAILABLE
    qr: QrResult = field(default_factory=QrResult)
    opinion: Opinion = gemini.NOT_CONFIGURED
    size: tuple[int, int] = (0, 0)  # of the photo that was read. Larger photos are shrunk first


@dataclass(frozen=True)
class Outcome:
    decision: Decision
    findings: list[Finding]
    confidence: int
    expired: bool
    edited: dict[str, str | None]


def new_verification(
    user: User | None,
    image: PreparedImage,
    image_path: str,
    evidence: Evidence,
    outcome: Outcome,
    timings: dict[str, int],
    settings: Settings,
) -> Verification:
    text, match, cnn = evidence.text, evidence.match, evidence.cnn

    def raw(name: str, length: int) -> str | None:
        found = getattr(text, name) if text else None
        return found.raw[:length] if found else None

    def day(name: str):
        found = getattr(text, name) if text else None
        return found.value if found else None

    return Verification(
        user_id=user.user_id if user else None,
        actor_role=user.role if user else Role.CONSUMER,
        batch_id=match.batch.batch_id if match and match.batch else None,
        medicine_id=evidence.medicine.medicine_id if evidence.medicine else None,
        image_path=image_path,
        verification_status=outcome.decision.status,
        details=VerificationDetail(
            ocr_medicine_name=match.name_read[:150] if match and match.name_read else None,
            ocr_batch_number=raw("batch_number", 100),
            ocr_manufacturing_date=day("manufacturing_date"),
            ocr_expiry_date=day("expiry_date"),
            ocr_composition=raw("composition", 150),
            ocr_manufacturer=raw("manufacturer", 150),
            qr_payload=evidence.qr.payload,
            fields_edited_by_user=outcome.edited or None,
            quality_score=evidence.quality.score,
            confidence=outcome.confidence,
            yolo_detected=bool(evidence.detection and evidence.detection.yolo_detected),
            cnn_score=cnn.score,
            database_match=_database_match(match),
            ai_analysis=json.dumps(_analysis(image, evidence, outcome, timings, settings)),
            findings=[
                VerificationFinding(kind=found.kind.value, description=found.description)
                for found in outcome.findings
            ],
        ),
    )


def _database_match(match: MatchResult | None) -> bool | None:
    """True: batch found and nothing differs. False: something differs. None: not known."""
    if match is None:
        return None
    if match.conflicts:
        return False
    return True if match.batch else None


def _analysis(
    image: PreparedImage,
    evidence: Evidence,
    outcome: Outcome,
    timings: dict[str, int],
    settings: Settings,
) -> dict:
    found, text, match, cnn = evidence.detection, evidence.text, evidence.match, evidence.cnn
    decision = outcome.decision
    read = text.to_dict() if text else None
    if read:
        read["lines"] = [
            {**line, "text": line["text"][:_MAX_LINE_LENGTH]}
            for line in read["lines"][:_MAX_STORED_LINES]
        ]
    return {
        "version": ANALYSIS_VERSION,
        "reason": decision.reason,
        "explanation": decision.explanation,
        "warnings": list(decision.warnings),
        "expired": outcome.expired,
        "ingredients": evidence.ingredients,
        "steps": steps(evidence),
        "quality": evidence.quality.to_dict(),
        "fields": _fields(image, text, match.fields) if match else [],
        "other_fields": _fields(image, text, match.others) if match else [],
        "detection": asdict(found) if found else None,
        "ocr": {"engine": settings.ocr_engine, **read} if read else None,
        "cnn": asdict(cnn),
        "qr": {"found": evidence.qr.found, "batch": evidence.qr.batch},
        "opinion": asdict(evidence.opinion),
        "visual": visual_score(cnn, evidence.opinion, settings),
        "models": _models(evidence, settings),
        "timings_ms": timings,
    }


def steps(evidence: Evidence) -> dict[str, str]:
    """What happened in each step, so that a missing model is never hidden."""
    text, match = evidence.text, evidence.match
    if text is None:
        reading = "skipped"
    elif not text.available:
        reading = "not_available"
    else:
        reading = "done" if text.lines else "no_text"
    visual = "done" if evidence.cnn.available else "not_available"
    return {
        "quality": "passed" if evidence.quality.usable else "failed",
        "detection": _detection_step(evidence.detection) if evidence.detection else "skipped",
        "ocr": reading,
        "cnn": visual if text is not None else "skipped",
        "matching": "done" if match else "skipped",
        "opinion": evidence.opinion.status,
    }


def _detection_step(found: DetectionResult) -> str:
    if found.method == "custom":
        return "found" if found.package else "nothing_found"
    return "not_available"  # the trained package model is missing; a fallback was used


def _fields(image: PreparedImage, text: OcrResult, items) -> list[dict]:
    """The comparison, with where each detail is in the photo as shares of its width and height."""
    height, width = image.pixels.shape[:2]
    rows = []
    for item in items:
        own = getattr(text, item.field)
        rows.append({**asdict(item), "area": corners(own.area if own else (), (width, height))})
    return rows


def corners(area: Area, size: tuple[int, int]) -> list[list[float]]:
    """Pixels as shares of the photo's width and height, so they fit it at any size."""
    width, height = size
    return [[round(x / width, 4), round(y / height, 4)] for x, y in area]


def visual_score(cnn: ClassifierResult, opinion: Opinion, settings: Settings) -> dict:
    """0 (clear signs of a fake) to 100 (no signs of one), from the model and Gemini together."""
    own = None if cnn.score is None else round(100 * (1 - cnn.score))
    other, share = opinion.score, settings.gemini_weight
    if own is not None and other is not None:
        together = round((1 - share) * own + share * other)
    else:
        together = own if other is None else other
    return {"score": together, "model": own, "gemini": other, "gemini_weight": share}


def _models(evidence: Evidence, settings: Settings) -> dict[str, str]:
    """Which model or version did each part, for anybody who wants to repeat the check."""
    found, cnn, opinion = evidence.detection, evidence.cnn, evidence.opinion
    detectors = {
        "custom": f"YOLOv8, own weights ({settings.yolo_weights.name})"
        if settings.yolo_weights
        else "YOLOv8, own weights",
        "generic": "YOLOv8n, general weights that do not know medicine packages",
        "opencv": "OpenCV outline search, no trained model",
    }
    reader = evidence.text
    return {
        "Package detection": detectors[found.method] if found else "not used",
        "Text reading": _reader_version(settings.ocr_engine)
        if reader and reader.available
        else "not used",
        "Visual model": f"{cnn.arch} {cnn.version}" if cnn.available else "not available",
        "Gemini": opinion.model if opinion.status == "done" else opinion.status.replace("_", " "),
        "Rules": f"version {ANALYSIS_VERSION}",
    }


@lru_cache
def _reader_version(engine: str) -> str:
    try:
        return f"{engine} {metadata.version(engine)}"
    except metadata.PackageNotFoundError:
        return engine
