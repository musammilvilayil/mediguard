"""Puts everything that was noticed into words: what speaks against the package (issues), and
what was read and agrees (evidence). Also works out how complete that evidence is.
"""

from dataclasses import dataclass
from datetime import date

from app.config import Settings
from app.database.models import FindingKind
from app.services.classifier import ClassifierResult
from app.services.decision import FIELD_NAMES, Doubts, is_expired
from app.services.detection import DetectionResult
from app.services.matching import FieldMatch, Match, MatchResult
from app.services.parsing import OcrResult
from app.services.qr import QrResult
from app.services.quality import QualityReport

CONFIDENCE_MEANING = (
    "How much of the needed evidence could be read clearly and compared with a record, "
    "from 0 to 100. It is not the chance that the medicine is genuine."
)
MAX_LENGTH = 500
# How much each detail counts. Together with the photo quality they add up to 100.
_WEIGHTS = {
    "medicine_name": 25,
    "batch_number": 25,
    "expiry_date": 20,
    "manufacturing_date": 10,
    "manufacturer": 10,
}
_QUALITY_WEIGHT = 10
_COMPARED = {Match.EXACT: 1.0, Match.CONFLICTING: 1.0, Match.PARTIAL: 0.5, Match.UNAVAILABLE: 0.25}
# A typed detail, a QR code or Gemini is weaker evidence than print that the app read itself.
_SOURCES = {"photo": 1.0, "typed": 0.7, "qr": 0.7, "ai": 0.5}
_IMPORTANT = ("medicine_name", "batch_number", "expiry_date")


@dataclass(frozen=True)
class Finding:
    kind: FindingKind
    description: str


def confidence(quality: QualityReport, match: MatchResult | None) -> int:
    if not quality.usable or match is None:
        return 0
    total = _QUALITY_WEIGHT * quality.score / 100
    for name, weight in _WEIGHTS.items():
        item = match.field(name)
        if item.readable and item.read:
            sure = (item.confidence or 0) * _SOURCES[item.source or "photo"]
            total += weight * _COMPARED[item.status] * sure
    return round(total)


def collect(
    *,
    quality: QualityReport,
    detection: DetectionResult | None,
    text: OcrResult | None,
    qr: QrResult,
    match: MatchResult | None,
    cnn: ClassifierResult,
    doubts: Doubts,
    edited: dict[str, str | None],
    settings: Settings,
    today: date,
) -> list[Finding]:
    issues = [issue.message for issue in quality.issues]
    evidence: list[str] = []
    if not quality.issues:
        evidence.append(f"The photo is clear. Its quality is {quality.score} out of 100.")

    if detection and detection.rules_out_a_package:
        issues.append("No medicine package was found in the photo.")
    if text and not text.available:
        issues.append("No text reader is installed, so the print could not be read.")
    elif text and text.lines:
        count, sure = len(text.lines), round(100 * text.mean_confidence)
        lines = "line" if count == 1 else "lines"
        evidence.append(f"{count} {lines} of print read, {sure}% clear on average.")

    if match and text:
        for item in match.everything:
            _describe(item, issues, evidence)
        printed = text.expiry_date.value if text.expiry_date else None
        if is_expired(match, printed, today):
            issues.insert(0, "This package is past its expiry date.")
        # Only a note. Anybody can print a company name, so it never counts for anything.
        if text.companies and match.status("manufacturer") is not Match.EXACT:
            evidence.append(
                f"The print names a company (“{text.companies[0]}”). "
                "Anybody can print one, so this proves nothing."
            )

    if doubts.dates_contradict:
        issues.append("The package says that it expires before it was made.")
    if qr.found:
        _describe_qr(qr, match, doubts, issues, evidence)
    for name, original in edited.items():
        _describe_edit(name, original, doubts, issues, evidence)
    if cnn.available and cnn.score >= settings.cnn_max_score:
        issues.append("The package looks similar to counterfeit examples.")
    elif cnn.available:
        evidence.append("The package does not look similar to the known counterfeit examples.")

    return [
        Finding(kind, description[:MAX_LENGTH])
        for kind, descriptions in ((FindingKind.ISSUE, issues), (FindingKind.EVIDENCE, evidence))
        for description in dict.fromkeys(descriptions)  # each one once, in order
    ]


def _describe(item: FieldMatch, issues: list[str], evidence: list[str]) -> None:
    name = FIELD_NAMES[item.field].capitalize()
    if item.status is Match.EXACT:
        evidence.append(f"{name} “{item.read}”: {_lower(item.note)}")
    elif item.status in (Match.CONFLICTING, Match.PARTIAL):
        # The same batch number in both, when it belongs to another medicine.
        same = item.reference is None or item.reference == item.read
        record = "" if same else f" The record says “{_readable(item)}”."
        issues.append(f"{name}: the package says “{item.read}”.{record} {item.note}")
    elif item.field in _IMPORTANT and not item.readable:
        issues.append(item.note.replace("This date", f"The {FIELD_NAMES[item.field]}"))
    elif item.field in ("medicine_name", "batch_number"):
        issues.append(f"{name} “{item.read}”: {_lower(item.note)}")


def _readable(item: FieldMatch) -> str:
    """Records keep whole days, such as 2028-02-29."""
    if not item.field.endswith("_date"):
        return item.reference
    day = date.fromisoformat(item.reference)
    return f"{day.day} {day:%b %Y}"


def _lower(sentence: str) -> str:
    return sentence[:1].lower() + sentence[1:]


def _describe_qr(
    qr: QrResult,
    match: MatchResult | None,
    doubts: Doubts,
    issues: list[str],
    evidence: list[str],
) -> None:
    evidence.append(
        f"QR code decoded: “{qr.payload}”. A QR code is easy to copy, "
        "so it does not prove that a medicine is genuine."
    )
    batch = match.field("batch_number") if match else None
    if doubts.other_batch_in_qr:
        issues.append(
            f"The QR code names batch “{doubts.other_batch_in_qr}”, "
            f"but the package says “{batch.read if batch else ''}”."
        )
    elif batch and batch.source == "qr":
        evidence.append("The batch number was found in the QR code, not in the print.")
    elif batch and batch.read and qr.batch:
        evidence.append("The QR code and the print name the same batch.")


def _describe_edit(
    name: str, original: str | None, doubts: Doubts, issues: list[str], evidence: list[str]
) -> None:
    label = FIELD_NAMES[name]
    if name in doubts.edited_against_photo:
        issues.append(f"The {label} was changed by hand, but the photo clearly shows “{original}”.")
    elif original:
        evidence.append(f"The {label} was changed by hand. The app had read “{original}”.")
    else:
        evidence.append(f"The {label} was typed in by hand.")
