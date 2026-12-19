"""Compares what was read from the package with the reference records.

Each field is exact, partial, conflicting or unavailable:
- exact        the same after removing differences that do not matter (case, spaces, "®")
- partial      close, but not the same, so it needs a person to look
- conflicting  clearly read, and different from the record
- unavailable  not read, read with low confidence, or nothing to compare with
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from rapidfuzz import fuzz
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import Settings
from app.database.models import Medicine, MedicineBatch
from app.services.ocr import DESCRIPTIONS, DateField, OcrResult, normalize_batch


class Match(StrEnum):
    EXACT = "exact"
    PARTIAL = "partial"
    CONFLICTING = "conflicting"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class FieldMatch:
    field: str
    status: Match
    read: str | None
    reference: str | None
    note: str
    # False when nothing was read, or not clearly enough to rely on.
    readable: bool = True


@dataclass(frozen=True)
class MatchResult:
    fields: tuple[FieldMatch, ...]
    batch: MedicineBatch | None
    medicine: Medicine | None
    name_read: str | None

    def status(self, field: str) -> Match:
        return next(item.status for item in self.fields if item.field == field)

    @property
    def conflicts(self) -> tuple[FieldMatch, ...]:
        return tuple(item for item in self.fields if item.status is Match.CONFLICTING)


def match_package(db: Session, ocr: OcrResult, settings: Settings) -> MatchResult:
    name_status, medicine, name_read = _match_name(db, ocr, settings)
    name_clear = any(line.confidence >= settings.ocr_min_confidence for line in ocr.name_candidates)
    batch_read = ocr.batch_number
    batch_sure = batch_read is not None and batch_read.confidence >= settings.ocr_min_confidence
    batches = _batches_numbered(db, batch_read.value) if batch_read else []

    batch, batch_field = None, None
    own = [b for b in batches if medicine and b.medicine_id == medicine.medicine_id]
    if batch_read is None:
        note = "No batch number could be read."
        batch_field = FieldMatch("batch_number", Match.UNAVAILABLE, None, None, note, False)
    elif not batch_sure:
        note = "The batch number was not read clearly enough to compare."
        batch_field = FieldMatch(
            "batch_number", Match.UNAVAILABLE, batch_read.raw, None, note, False
        )
    elif own:
        batch = own[0]
        note = "This batch is in the records for this medicine."
        batch_field = FieldMatch(
            "batch_number", Match.EXACT, batch_read.raw, batch.batch_number, note
        )
    elif batches and medicine and name_status is Match.EXACT:
        other = batches[0].medicine
        note = f"In the records, this batch number belongs to {other.medicine_name}."
        batch_field = FieldMatch(
            "batch_number", Match.CONFLICTING, batch_read.raw, batches[0].batch_number, note
        )
    else:
        similar = _similar_batch(db, medicine, batch_read.value) if medicine else None
        if similar:
            note = "Close to a recorded batch number. Compare it with the package by eye."
            batch_field = FieldMatch(
                "batch_number", Match.PARTIAL, batch_read.raw, similar.batch_number, note
            )
        else:
            note = (
                "This batch is not in the records. The records may be incomplete, "
                "so this alone does not mean anything is wrong."
            )
            batch_field = FieldMatch("batch_number", Match.UNAVAILABLE, batch_read.raw, None, note)

    return MatchResult(
        fields=(
            _name_field(name_status, medicine, name_read, name_clear),
            batch_field,
            _date_field("manufacturing_date", ocr.manufacturing_date, batch, settings),
            _date_field("expiry_date", ocr.expiry_date, batch, settings),
        ),
        batch=batch,
        medicine=medicine,
        name_read=name_read,
    )


# --- Name ----------------------------------------------------------------------


def normalize_name(text: str) -> str:
    """Lower case words and numbers, with "Demoxil250mg" split into "demoxil 250 mg".

    One digit inside a word ("Samplomo1") stays there: it is usually a misread letter.
    """
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    plain = re.sub(r"(?<=[a-z])(?=\d{2,}|\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu)\b)", " ", plain)
    plain = re.sub(r"\b(\d+(?:\.\d+)?)(?=[a-z])", r"\1 ", plain)
    return " ".join(re.findall(r"[a-z][a-z0-9]*|\d+(?:\.\d+)?", plain))


def _numbers(name: str) -> set[str]:
    return {token for token in name.split() if token[0].isdigit()}


def _match_name(
    db: Session, ocr: OcrResult, settings: Settings
) -> tuple[Match, Medicine | None, str | None]:
    lines = [line for line in ocr.name_candidates if line.confidence >= settings.ocr_min_confidence]
    largest = ocr.name_candidates[0].text if ocr.name_candidates else None
    if not lines:
        return Match.UNAVAILABLE, None, largest

    # The strength is often printed apart from the brand: "Samplomol" above "500 mg".
    clear_text = normalize_name(
        " ".join(line.text for line in ocr.lines if line.confidence >= settings.ocr_min_confidence)
    )
    strengths = set(re.findall(r"(\d+(?:\.\d+)?) (?:mg|mcg|g|ml|iu)\b", clear_text))

    exact: list[tuple[int, Medicine, str]] = []
    close: list[tuple[float, Medicine, str]] = []
    for medicine in db.scalars(select(Medicine)):
        reference = normalize_name(medicine.medicine_name)
        words = {word for word in reference.split() if not word[0].isdigit()}
        strength = _numbers(reference)
        for line in lines:
            read = normalize_name(line.text)
            printed = _numbers(read)
            same_words = words <= set(read.split())
            if same_words and (strength <= printed or (not printed and strength <= strengths)):
                exact.append((len(reference), medicine, line.text))
            elif same_words and not printed and not strengths:
                close.append((100, medicine, line.text))  # the strength could not be read
            elif not printed or printed == strength:
                # 500 and 650 look alike as text but are different medicines, hence the check.
                extra = set(DESCRIPTIONS.findall(read)) - words
                core = " ".join(word for word in read.split() if word not in extra)
                close.append((fuzz.ratio(reference, core), medicine, line.text))
    if exact:
        _, medicine, read = max(exact, key=lambda item: item[0])
        return Match.EXACT, medicine, read
    close = [item for item in close if item[0] >= settings.match_partial_score]
    if close:
        # Several strengths can be equally close. Prefer the one this batch belongs to.
        number = ocr.batch_number.value if ocr.batch_number else ""
        owners = {batch.medicine_id for batch in _batches_numbered(db, number)} if number else set()
        _, medicine, read = max(close, key=lambda i: (i[1].medicine_id in owners, i[0]))
        return Match.PARTIAL, medicine, read
    return Match.UNAVAILABLE, None, largest


def _name_field(
    status: Match, medicine: Medicine | None, read: str | None, clear: bool
) -> FieldMatch:
    note = {
        Match.EXACT: "This name is in the records.",
        Match.PARTIAL: (
            "Close to a recorded name, but not the same. Check the spelling and strength by eye."
        ),
        Match.UNAVAILABLE: (
            "This name is not in the records. The records may be incomplete."
            if clear
            else "No medicine name could be read clearly."
        ),
    }[status]
    reference = medicine.medicine_name if medicine else None
    return FieldMatch("medicine_name", status, read, reference, note, clear)


# --- Batch and dates -------------------------------------------------------------


def _batches_numbered(db: Session, number: str) -> list[MedicineBatch]:
    stored = func.upper(MedicineBatch.batch_number)
    for character in (" ", "-", "/", "."):
        stored = func.replace(stored, character, "")
    query = (
        select(MedicineBatch).options(joinedload(MedicineBatch.medicine)).where(stored == number)
    )
    return list(db.scalars(query))


def _similar_batch(db: Session, medicine: Medicine, number: str) -> MedicineBatch | None:
    """A batch of this medicine that differs only by letters and digits that look alike."""

    def shape(value: str) -> str:
        return normalize_batch(value).translate(str.maketrans("OQDILSBZG", "000115826"))

    query = select(MedicineBatch).where(MedicineBatch.medicine_id == medicine.medicine_id)
    return next((b for b in db.scalars(query) if shape(b.batch_number) == shape(number)), None)


def _date_field(
    field: str, read: DateField | None, batch: MedicineBatch | None, settings: Settings
) -> FieldMatch:
    reference: date | None = getattr(batch, field) if batch else None
    shown = reference.isoformat() if reference else None
    if read is None:
        note = "This date could not be read."
        return FieldMatch(field, Match.UNAVAILABLE, None, shown, note, False)
    if read.confidence < settings.ocr_min_confidence:
        note = "This date was not read clearly enough to compare."
        return FieldMatch(field, Match.UNAVAILABLE, read.raw, shown, note, False)
    if reference is None:
        note = "There is no recorded date to compare with."
        return FieldMatch(field, Match.UNAVAILABLE, read.raw, None, note)
    same = (
        (read.value.year, read.value.month) == (reference.year, reference.month)
        if read.month_only
        else read.value == reference
    )
    if same:
        return FieldMatch(field, Match.EXACT, read.raw, shown, "The same as the record.")
    return FieldMatch(field, Match.CONFLICTING, read.raw, shown, "Different from the record.")
