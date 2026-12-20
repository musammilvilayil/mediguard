"""Details that somebody corrected in the form before the final check.

Nothing is overwritten silently: the changed details are marked, what the photo said is kept,
and a correction that goes against clear print cannot make a package appear genuine.
"""

from dataclasses import replace
from datetime import date

from sqlalchemy.orm import Session

from app.config import Settings
from app.errors import ApiError
from app.services.decision import FIELD_NAMES
from app.services.matching import (
    Match,
    MatchResult,
    is_certain,
    match_package,
    same_batch_shape,
    same_date,
)
from app.services.parsing import (
    FIELDS,
    DateField,
    Field,
    OcrResult,
    normalize_batch,
    parse_date,
    plain_name,
)

DATES = ("manufacturing_date", "expiry_date")


def typed_field(name: str, text: str) -> Field | DateField | None:
    """What somebody typed, read like print. Empty text means that the package does not say it."""
    text = " ".join(text.split())
    if not text:
        return None
    if name in DATES:
        found = parse_date(text, end_of_month=name == "expiry_date")
        if found is None:
            raise ApiError(
                422,
                "invalid_date",
                f"The {FIELD_NAMES[name]} “{text[:30]}” is not a date. Write it as printed, for "
                "example 02/2028 or 29/02/2028.",
            )
        return DateField(found[0], found[1], 1.0, found[2], source="typed")
    if name == "batch_number":
        number = normalize_batch(text)
        return Field(text, number, 1.0, source="typed") if number else None
    return Field(text, text, 1.0, source="typed")


def apply(
    text: OcrResult, typed: dict[str, str], settings: Settings
) -> tuple[OcrResult, dict[str, str | None]]:
    """(text with the corrections, {changed detail: what the photo said}).

    A detail that is missing from `typed`, or the same as the app read, is not a change.
    """
    changes, original = {}, {}
    for name in FIELDS:
        if name not in typed:
            continue
        own, new = getattr(text, name), typed_field(name, typed[name])
        if not _same(name, own, new):
            changes[name] = new
            original[name] = own.raw[:150] if own else None
    return replace(text, **changes), original


def _same(name: str, own: Field | DateField | None, new: Field | DateField | None) -> bool:
    if own is None or new is None:
        return own is new
    if name in DATES:
        return (own.value, own.month_only) == (new.value, new.month_only)
    if name == "batch_number":
        return own.value == new.value

    def plain(value: str) -> str:
        return " ".join(value.casefold().split())

    return plain(new.raw) in {plain(own.value), plain(own.raw)}


def settle_name(text: OcrResult, match: MatchResult) -> OcrResult:
    """Takes the line that fits a recorded name as the name, instead of the largest print."""
    line = next((o for o in text.name_candidates if o.text == match.name_read), None)
    own = text.medicine_name
    if match.medicine is None or line is None or (own and own.source != "photo"):
        return text
    labelled = bool(own and own.labelled and own.raw == line.text.strip())
    area = line.part(0, len(line.text))
    name = Field(line.text.strip(), plain_name(line.text), line.confidence, area, labelled)
    return replace(text, medicine_name=name)


def match_with_edits(
    db: Session,
    read: OcrResult,
    final: OcrResult,
    before: MatchResult,
    edited: dict[str, str | None],
    settings: Settings,
) -> tuple[MatchResult, tuple[str, ...]]:
    """(comparison of the corrected details, corrections that go against clear print)."""
    if not edited:
        return before, ()
    after = match_package(db, final, settings)
    against = tuple(
        name for name in edited if _goes_against_print(name, read, before, after, settings)
    )
    return _without_typing_errors(before, after, edited), against


def _goes_against_print(
    name: str, read: OcrResult, before: MatchResult, after: MatchResult, settings: Settings
) -> bool:
    """The corrected detail matches the record, but the clear print did not."""
    own = getattr(read, name)
    if after.status(name) is not Match.EXACT or own is None:
        return False
    if own.confidence < settings.ocr_min_confidence:
        return False
    if name == "medicine_name":
        return before.status(name) is Match.CONFLICTING or (
            before.medicine is not None and before.medicine is not after.medicine
        )
    if not is_certain(own):
        return False
    if name == "batch_number":
        # 0 and O look alike, so a person may well correct the app here.
        return not same_batch_shape(own.value, after.batch.batch_number)
    if name in DATES:
        recorded: date = getattr(after.batch, name)
        return not same_date(own, recorded)
    return before.status(name) is Match.CONFLICTING


def _without_typing_errors(
    before: MatchResult, after: MatchResult, edited: dict[str, str | None]
) -> MatchResult:
    """A typed detail that differs, where the print agreed, is a typing error. Not suspicious."""

    def corrected(items):
        return tuple(
            replace(
                item,
                status=Match.PARTIAL,
                note=f"This was typed in. The photo shows “{edited[item.field]}”, "
                "which agrees with the record.",
            )
            if item.field in edited
            and item.status is Match.CONFLICTING
            and before.status(item.field) is Match.EXACT
            else item
            for item in items
        )

    return replace(after, fields=corrected(after.fields), others=corrected(after.others))
