"""The decision rules. Plain rules on purpose, so every result can be explained.

    photo unusable, or name or batch number unreadable   UNABLE_TO_VERIFY
    a labelled detail clearly differs from the record,
      the package expires before it was made,
      or its QR code names another batch than the print,
      and the record confirms the print                  SUSPICIOUS (blurry photo: UNABLE)
    name, batch number and expiry date all match,
      nothing is in doubt, and the visual check passes   APPEARS_GENUINE
    anything else                                        UNABLE_TO_VERIFY

An unreadable photo or a missing record is never a reason to call a package suspicious.
A QR code can contradict confirmed print, but it never makes a package genuine. The wording of a
company name and Gemini's opinion never decide a result alone.
"""

from collections.abc import Iterable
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
    "composition": "composition",
    "batch_number": "batch number",
    "manufacturer": "manufacturer",
    "manufacturing_date": "manufacturing date",
    "expiry_date": "expiry date",
}
NEEDED = ("medicine_name", "batch_number", "expiry_date")
NO_VERDICT = "This says nothing about the medicine."
RECOMMENDATIONS = {
    VerificationStatus.APPEARS_GENUINE: (
        "The package is consistent with the reference. Consult a pharmacist if the packaging "
        "looks unusual."
    ),
    VerificationStatus.SUSPICIOUS: (
        "Do not use it based on this check alone. Keep the pack, and consult a licensed "
        "pharmacist, the manufacturer or the medicines regulator."
    ),
    VerificationStatus.UNABLE_TO_VERIFY: (
        "Take a sharper, well-lit photo of the label and the company name, or ask a pharmacist."
    ),
}


@dataclass(frozen=True)
class Doubts:
    """What else was noticed, besides the comparison with the record."""

    # The package says that it expires before it was made.
    dates_contradict: bool = False
    # The batch number in the QR code, when it is not the printed one.
    other_batch_in_qr: str | None = None
    # Details that somebody changed, although the photo clearly shows something else.
    edited_against_photo: tuple[str, ...] = ()
    # Gemini's opinion as a share from 0 to 1, where 1 is the most suspicious.
    ai_suspicion: float | None = None


NO_DOUBTS = Doubts()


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
    doubts: Doubts = NO_DOUBTS,
) -> Decision:
    problems = " ".join(issue.message for issue in quality.issues)
    if not quality.usable:
        return _unable("image_unusable", f"{problems} The package was not checked. {NO_VERDICT}")
    if detection is None or detection.rules_out_a_package or match is None:
        return _unable("no_package", f"No medicine package was found in the photo. {NO_VERDICT}")

    warnings = _warnings(quality, cnn, match, today)
    summary = _summary(match)

    unread = [name for name in NEEDED[:2] if not match.field(name).readable]
    if unread:
        text = (
            f"The {_names(unread)} could not be read clearly, and the check needs it. "
            f"{problems} {NO_VERDICT} {summary}"
        )
        return _unable("evidence_missing", " ".join(text.split()), warnings)

    differences = [item.field for item in match.conflicts]
    if differences or doubts.dates_contradict:
        what = (
            f"The {_names(differences)} on the package {'does' if len(differences) == 1 else 'do'} "
            "not agree with the reference record."
            if differences
            else "The package says that it expires before it was made."
        )
        typed = bool(differences) and all(match.field(n).source == "typed" for n in differences)
        if _is_blurry(quality) and not typed:
            # Print in a blurry photo is easily misread, so this could be a reading error.
            text = f"{what} The photo is blurry, so this may be a reading error. {summary}"
            return _unable("photo_unclear", text, warnings)
        return Decision(
            VerificationStatus.SUSPICIOUS,
            "record_conflict" if differences else "dates_contradict",
            f"{what} {summary}",
            warnings,
        )

    unmatched = [name for name in NEEDED if match.status(name) is not Match.EXACT]
    if unmatched:
        text = (
            f"The {_names(unmatched)} could not be confirmed against a reference record. "
            f"{NO_VERDICT} {summary}"
        )
        return _unable("not_confirmed", text, warnings)
    if doubts.other_batch_in_qr and not _is_blurry(quality) and not doubts.edited_against_photo:
        return Decision(
            VerificationStatus.SUSPICIOUS,
            "qr_mismatch",
            f"The printed details match the reference record, but the QR code names another batch. "
            f"{summary}",
            warnings,
        )
    if held_back := _held_back(quality, match, cnn, settings, doubts):
        reason, why = held_back
        text = f"{why}, so the package cannot be called genuine. {summary}"
        return _unable(reason, text, warnings)
    return Decision(
        VerificationStatus.APPEARS_GENUINE,
        "record_match",
        "The printed details agree with the reference record. A careful copy could show the same "
        f"details, so this is not proof. {summary}",
        warnings,
    )


def _held_back(
    quality: QualityReport,
    match: MatchResult,
    cnn: ClassifierResult,
    settings: Settings,
    doubts: Doubts,
) -> tuple[str, str] | None:
    """(reason, sentence) if something is in doubt although the needed details match."""
    matches = "The printed details match the reference record, but"
    if _is_blurry(quality):
        return "photo_unclear", f"{matches} the photo is blurry and print may be misread"
    if doubts.edited_against_photo:
        names = _names(doubts.edited_against_photo)
        return "edited", (
            f"The details match the reference record only after the {names} was changed by hand, "
            "and the photo clearly shows something else"
        )
    if all(match.field(name).source == "ai" for name in NEEDED):
        return "ai_only", "The details were read by Gemini only, and not by the app itself"
    unsure = [item.field for item in match.everything if item.status is Match.PARTIAL]
    if unsure:
        return "in_doubt", f"{matches} the {_names(unsure)} is in doubt"
    if cnn.available:
        scores = [cnn.score]
        if doubts.ai_suspicion is not None:
            # Gemini can make this check stricter, but never more lenient.
            share = settings.gemini_weight
            scores.append((1 - share) * cnn.score + share * doubts.ai_suspicion)
        if max(scores) >= settings.cnn_max_score:
            return "visual_check", f"{matches} the package looks similar to counterfeit examples"
    return None


def recommendation(status: VerificationStatus, *, expired: bool) -> str:
    """What to do next. Never an instruction to take a medicine or to throw it away."""
    text = RECOMMENDATIONS[status]
    if expired:
        text += " It is past its expiry date, so ask a pharmacist what to do with it."
    return text


def is_expired(match: MatchResult | None, printed: date | None, today: date) -> bool:
    recorded = match.batch.expiry_date if match and match.batch else None
    return any(day is not None and day < today for day in (recorded, printed))


def _is_blurry(quality: QualityReport) -> bool:
    return any(issue.code == "blurry" for issue in quality.issues)


def _unable(reason: str, explanation: str, warnings: tuple[str, ...] = ()) -> Decision:
    return Decision(VerificationStatus.UNABLE_TO_VERIFY, reason, explanation.strip(), warnings)


def _names(fields: Iterable[str]) -> str:
    return " and ".join(FIELD_NAMES[name] for name in fields)


def _summary(match: MatchResult) -> str:
    groups = (
        ("Matched", Match.EXACT),
        ("Close but not the same", Match.PARTIAL),
        ("Different", Match.CONFLICTING),
        ("Not compared", Match.UNAVAILABLE),
    )
    parts = []
    for label, status in groups:
        # Composition and manufacturer are extra, so they are only named when they were compared.
        shown = match.fields if status is Match.UNAVAILABLE else match.everything
        names = [FIELD_NAMES[item.field] for item in shown if item.status is status]
        if names:
            parts.append(f"{label}: {', '.join(names)}.")
    return " ".join(parts)


def _warnings(
    quality: QualityReport, cnn: ClassifierResult, match: MatchResult, today: date
) -> tuple[str, ...]:
    warnings = [issue.message for issue in quality.issues]
    recorded = match.batch.expiry_date if match.batch else None
    if recorded and recorded < today:
        warnings.insert(0, "This batch is past its expiry date. Ask a pharmacist about it.")
    if not cnn.available:
        warnings.append("The visual model is not available, so the package's look was not checked.")
    return tuple(warnings)
