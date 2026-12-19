"""The decision rules. Plain rules on purpose, so every result can be explained.

    photo unusable, or name or batch number unreadable   UNABLE_TO_VERIFY
    batch number or a date differs from the record       SUSPICIOUS
    name, batch number and expiry date all match,
      nothing differs, and the visual check passes       APPEARS_GENUINE
    anything else                                        UNABLE_TO_VERIFY

An unreadable photo or a missing record is never a reason to call a package suspicious.
"""

from dataclasses import dataclass
from datetime import date

from app.config import Settings
from app.database.models import VerificationStatus
from app.services.classifier import ClassifierResult
from app.services.detection import DetectionResult
from app.services.matching import Match, MatchResult
from app.services.quality import QualityReport

FIELD_NAMES = {
    "medicine_name": "medicine name",
    "batch_number": "batch number",
    "manufacturing_date": "manufacturing date",
    "expiry_date": "expiry date",
}
NO_VERDICT = "This says nothing about the medicine."


@dataclass(frozen=True)
class Decision:
    status: VerificationStatus
    # A short code for why, used in statistics and tests.
    reason: str
    explanation: str
    warnings: tuple[str, ...] = ()


def decide(
    quality: QualityReport,
    detection: DetectionResult | None,
    match: MatchResult | None,
    cnn: ClassifierResult,
    settings: Settings,
    today: date,
) -> Decision:
    if not quality.usable:
        problems = " ".join(i.message for i in quality.issues if i.severity == "blocking")
        return _unable("image_unusable", f"{problems} The package was not checked. {NO_VERDICT}")
    if detection is None or detection.rules_out_a_package or match is None:
        return _unable("no_package", f"No medicine package was found in the photo. {NO_VERDICT}")

    warnings = _warnings(quality, cnn, match, today)
    summary = _summary(match)

    unread = [
        item.field
        for item in match.fields
        if item.field in ("medicine_name", "batch_number") and not item.readable
    ]
    if unread:
        missing = " and ".join(FIELD_NAMES[name] for name in unread)
        text = f"The {missing} could not be read clearly, and the check needs it. {NO_VERDICT}"
        return _unable("evidence_missing", f"{text} {summary}", warnings)

    if match.conflicts:
        differences = " and ".join(FIELD_NAMES[item.field] for item in match.conflicts)
        return Decision(
            VerificationStatus.SUSPICIOUS,
            "record_conflict",
            f"The {differences} on the package does not agree with the reference record. "
            "Do not use this medicine until a pharmacist or the manufacturer has checked it. "
            f"{summary}",
            warnings,
        )

    needed = ("medicine_name", "batch_number", "expiry_date")
    unmatched = [name for name in needed if match.status(name) is not Match.EXACT]
    if unmatched:
        names = " and ".join(FIELD_NAMES[name] for name in unmatched)
        return _unable(
            "not_confirmed",
            f"The {names} could not be confirmed against a reference record. {NO_VERDICT} "
            f"{summary}",
            warnings,
        )
    if cnn.available and cnn.score >= settings.cnn_max_score:
        return _unable(
            "visual_check",
            "The printed details match the reference record, but the package looks similar to "
            f"counterfeit examples, so it cannot be called genuine. {summary}",
            warnings,
        )
    return Decision(
        VerificationStatus.APPEARS_GENUINE,
        "record_match",
        "The printed details agree with the reference record. A careful copy could show the same "
        f"details, so this is not proof. {summary}",
        warnings,
    )


def _unable(reason: str, explanation: str, warnings: tuple[str, ...] = ()) -> Decision:
    return Decision(VerificationStatus.UNABLE_TO_VERIFY, reason, explanation.strip(), warnings)


def _summary(match: MatchResult) -> str:
    groups = (
        ("Matched", Match.EXACT),
        ("Close but not the same", Match.PARTIAL),
        ("Different", Match.CONFLICTING),
        ("Not compared", Match.UNAVAILABLE),
    )
    parts = []
    for label, status in groups:
        names = [FIELD_NAMES[item.field] for item in match.fields if item.status is status]
        if names:
            parts.append(f"{label}: {', '.join(names)}.")
    return " ".join(parts)


def _warnings(
    quality: QualityReport, cnn: ClassifierResult, match: MatchResult, today: date
) -> tuple[str, ...]:
    warnings = [issue.message for issue in quality.issues]
    recorded = match.batch.expiry_date if match.batch else None
    if recorded and recorded < today:
        warnings.insert(0, "This batch is past its expiry date. Do not use it.")
    if not cnn.available:
        warnings.append("The visual model is not available, so the package's look was not checked.")
    return tuple(warnings)
