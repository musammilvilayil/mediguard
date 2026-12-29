"""Compares what was read from the package with the reference records.

Each field is exact, partial, conflicting or unavailable:
- exact        the same after removing differences that do not matter (case, spaces, "®")
- partial      close but not the same, or different without being sure what the print means,
               so it needs a person to look
- conflicting  clearly read next to its label, and different from the record
- unavailable  not read, read with low confidence, or nothing to compare with

Text that Gemini read, and print without a label, can be partial but never conflicting.
"""

import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from rapidfuzz import fuzz
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import Settings
from app.database.models import DataSource, Medicine, MedicineBatch
from app.services.parsing import (
    DESCRIPTIONS,
    DateField,
    Field,
    OcrResult,
    TextLine,
    doses,
    normalize_batch,
)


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
    confidence: float | None = None
    # Where the value comes from: "photo", "qr", "ai" or "typed".
    source: str | None = None


@dataclass(frozen=True)
class MatchResult:
    fields: tuple[FieldMatch, ...]  # name, batch number and the two dates
    batch: MedicineBatch | None
    medicine: Medicine | None
    name_read: str | None
    others: tuple[FieldMatch, ...] = ()  # composition and manufacturer
    # The recorded name, when the printed one is nearly but not quite the same.
    misspelling_of: str | None = None

    @property
    def everything(self) -> tuple[FieldMatch, ...]:
        return (*self.fields, *self.others)

    def field(self, name: str) -> FieldMatch:
        return next(item for item in self.everything if item.field == name)

    def status(self, name: str) -> Match:
        return self.field(name).status

    @property
    def conflicts(self) -> tuple[FieldMatch, ...]:
        return tuple(item for item in self.everything if item.status is Match.CONFLICTING)


def match_package(db: Session, ocr: OcrResult, settings: Settings) -> MatchResult:
    name = _match_name(db, ocr, settings)
    batch, batch_field = _match_batch(db, ocr.batch_number, name, settings)
    if (
        name.misspelled
        and batch
        and name.source == "photo"
        and name.confidence >= settings.name_sure_confidence
    ):
        # The batch belongs to the medicine with the right name, so this is not another brand.
        name = replace(name, status=Match.CONFLICTING)
    return MatchResult(
        fields=(
            _name_field(name),
            batch_field,
            _date_field("manufacturing_date", ocr.manufacturing_date, batch, settings),
            _date_field("expiry_date", ocr.expiry_date, batch, settings),
        ),
        batch=batch,
        medicine=name.medicine,
        name_read=name.read,
        others=(
            _composition_field(ocr, name.medicine, settings),
            _maker_field(ocr, name.medicine, settings),
        ),
        misspelling_of=name.medicine.medicine_name if name.misspelled else None,
    )


def is_certain(field: Field | DateField) -> bool:
    """Whether a difference from the record means something. A guess or Gemini is not enough."""
    return field.labelled and field.source != "ai"


# --- Name ----------------------------------------------------------------------


def normalize_name(text: str) -> str:
    """Lower case words and numbers, with "Demoxil250mg" split into "demoxil 250 mg".

    One digit inside a word ("Samplomo1") stays there: it is usually a misread letter.
    """
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    plain = re.sub(r"(?<=\d),(?=\d{1,2}\b)", ".", plain)  # "12,5 mg"
    plain = re.sub(r"(?<=[a-z])(?=\d{2,}|\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu)\b)", " ", plain)
    plain = re.sub(r"\b(\d+(?:\.\d+)?)(?=[a-z])", r"\1 ", plain)
    return " ".join(re.findall(r"[a-z][a-z0-9]*|\d+(?:\.\d+)?", plain))


def _words(text: str) -> list[str]:
    """The words of a name, without its strength and form."""
    words = normalize_name(DESCRIPTIONS.sub(" ", normalize_name(text))).split()
    return [word for word in words if not word[0].isdigit()]


def _numbers(name: str) -> set[str]:
    return {token for token in name.split() if token[0].isdigit()}


@dataclass(frozen=True)
class _Name:
    status: Match
    medicine: Medicine | None
    read: str | None
    confidence: float = 0
    source: str = "photo"
    clear: bool = True
    # Different letters. Not set when only the strength is missing, or when the letters that
    # differ look alike ("Samplomo1"), which is nearly always a reading error.
    misspelled: bool = False


def name_lines(ocr: OcrResult) -> tuple[tuple[TextLine, ...], str]:
    """Where to look for the name, and who read it. What somebody typed is the only candidate."""
    stated = ocr.medicine_name
    if stated is None or stated.source == "photo":
        return ocr.name_candidates, "photo"
    line = TextLine(stated.value, stated.confidence, 0, 0, 0, 0)
    return ((line,) if stated.source == "typed" else (line, *ocr.name_candidates)), stated.source


# The medicine list also holds products of official sources that have no batch records. A package
# cannot be compared with those, and a similar name among them would only be a false alarm.
_COMPARABLE = select(Medicine).where(
    or_(
        Medicine.batches.any(),
        Medicine.source_id.is_(None),
        Medicine.source.has(DataSource.is_demo.is_(True)),
    )
)


def _match_name(db: Session, ocr: OcrResult, settings: Settings) -> _Name:
    candidates, source = name_lines(ocr)
    lines = [line for line in candidates if line.confidence >= settings.ocr_min_confidence]
    largest = candidates[0].text if candidates else None
    if not lines:
        return _Name(Match.UNAVAILABLE, None, largest, source=source, clear=False)

    # The strength is often printed apart from the brand: "Samplomol" above "500 mg".
    clear_text = " ".join(
        line.text for line in ocr.lines if line.confidence >= settings.ocr_min_confidence
    )
    if ocr.composition and ocr.composition.source != "photo":
        clear_text = f"{clear_text} {ocr.composition.value}"
    strengths = set(re.findall(r"(\d+(?:\.\d+)?) (?:mg|mcg|g|ml|iu)\b", normalize_name(clear_text)))

    exact: list[tuple[int, Medicine, TextLine]] = []
    close: list[tuple[float, Medicine, TextLine, bool]] = []
    for medicine in db.scalars(_COMPARABLE):
        reference = normalize_name(medicine.medicine_name)
        words = {word for word in reference.split() if not word[0].isdigit()}
        strength = _numbers(reference)
        brand = " ".join(word for word in reference.split() if word not in strength)
        for line in lines:
            read = normalize_name(line.text)
            printed = _numbers(read)
            # The reader often drops the space of a name: "NeorelaxMR".
            printed_words = set(read.split())
            same_words = words <= printed_words or brand.replace(" ", "") in printed_words
            if same_words and (strength <= printed or (not printed and strength <= strengths)):
                exact.append((len(reference), medicine, line))
            elif same_words and not printed and not strengths:
                close.append((100, medicine, line, False))  # the strength could not be read
            elif not printed or printed == strength:
                # 500 and 650 look alike as text but are different medicines, hence the check.
                extra = set(DESCRIPTIONS.findall(read)) - words
                core = " ".join(word for word in read.split() if word not in extra)
                misspelled = not same_words and _shape(core) not in map(_shape, (reference, brand))
                # The strength can be printed elsewhere, so the brand is compared alone too.
                alone = brand if not printed and strength <= strengths else reference
                score = max(fuzz.ratio(reference, core), fuzz.ratio(alone, core))
                close.append((score, medicine, line, misspelled))
    if exact:
        _, medicine, line = max(exact, key=lambda item: item[0])
        return _Name(Match.EXACT, medicine, line.text, line.confidence, source)
    close = [item for item in close if item[0] >= settings.match_partial_score]
    if close:
        # Several strengths can be equally close. Prefer the one this batch belongs to.
        number = ocr.batch_number.value if ocr.batch_number else ""
        owners = {batch.medicine_id for batch in _batches_numbered(db, number)} if number else set()
        _, medicine, line, misspelled = max(close, key=lambda i: (i[1].medicine_id in owners, i[0]))
        # The same spelling in large print and on a sticker: the clearest one counts.
        confidence = max(o.confidence for o in lines if _words(o.text) == _words(line.text))
        return _Name(Match.PARTIAL, medicine, line.text, confidence, source, misspelled=misspelled)
    return _Name(Match.UNAVAILABLE, None, largest, source=source)


def _shape(text: str) -> str:
    """The text with letters and digits that look alike made equal."""
    text = normalize_batch(text).replace("RN", "M").replace("VV", "W")
    # "CL" looks like a D, and like "CI", as in "HCl".
    text = text.replace("CL", "D").replace("CI", "D")
    return text.translate(str.maketrans("OQDILSBZG", "000115826"))


def _name_field(name: _Name) -> FieldMatch:
    reference = name.medicine.medicine_name if name.medicine else None
    note = {
        Match.EXACT: "This name is in the records.",
        Match.PARTIAL: (
            f"Possible misspelling of {reference}. Compare the package by eye."
            if name.misspelled
            else "Close to a recorded name, but not the same. "
            "Check the spelling and strength by eye."
        ),
        Match.CONFLICTING: (
            f"Possible misspelling of {reference}. The batch number belongs to {reference}, "
            "but the name on the package is spelled differently."
        ),
        Match.UNAVAILABLE: (
            "This name is not in the records. The records may be incomplete."
            if name.clear
            else "No medicine name could be read clearly."
        ),
    }[name.status]
    return FieldMatch(
        "medicine_name",
        name.status,
        name.read,
        reference,
        note,
        name.clear,
        name.confidence or None,
        name.source if name.read else None,
    )


# --- Batch and dates -------------------------------------------------------------


def _match_batch(
    db: Session, read: Field | None, name: _Name, settings: Settings
) -> tuple[MedicineBatch | None, FieldMatch]:
    def field(status: Match, reference: str | None, note: str, readable: bool = True) -> FieldMatch:
        raw, confidence, source = (
            (read.raw, read.confidence, read.source) if read else (None, None, None)
        )
        return FieldMatch(
            "batch_number", status, raw, reference, note, readable, confidence, source
        )

    if read is None:
        return None, field(Match.UNAVAILABLE, None, "No batch number could be read.", False)
    if read.confidence < settings.ocr_min_confidence:
        note = "The batch number was not read clearly enough to compare."
        return None, field(Match.UNAVAILABLE, None, note, False)

    medicine, batches = name.medicine, _batches_numbered(db, read.value)
    if own := [b for b in batches if medicine and b.medicine_id == medicine.medicine_id]:
        note = "This batch is in the records for this medicine."
        return own[0], field(Match.EXACT, own[0].batch_number, note)
    if batches and medicine and name.status is Match.EXACT:
        other = batches[0].medicine
        note = f"In the records, this batch number belongs to {other.medicine_name}."
        status = Match.CONFLICTING if is_certain(read) else Match.PARTIAL
        return None, field(status, batches[0].batch_number, note)
    if medicine and (similar := _similar_batch(db, medicine, read.value)):
        note = "Close to a recorded batch number. Compare it with the package by eye."
        return None, field(Match.PARTIAL, similar.batch_number, note)
    note = (
        "This batch is not in the records. The records may be incomplete, "
        "so this alone does not mean anything is wrong."
    )
    return None, field(Match.UNAVAILABLE, None, note)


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
    query = select(MedicineBatch).where(MedicineBatch.medicine_id == medicine.medicine_id)
    return next((b for b in db.scalars(query) if same_batch_shape(b.batch_number, number)), None)


def same_batch_shape(one: str, other: str) -> bool:
    return _shape(one) == _shape(other)


def _date_field(
    field: str, read: DateField | None, batch: MedicineBatch | None, settings: Settings
) -> FieldMatch:
    reference: date | None = getattr(batch, field) if batch else None
    shown = reference.isoformat() if reference else None
    if read is None:
        note = "This date could not be read."
        return FieldMatch(field, Match.UNAVAILABLE, None, shown, note, False)

    def result(status: Match, note: str, readable: bool = True) -> FieldMatch:
        return FieldMatch(
            field, status, read.raw, shown, note, readable, read.confidence, read.source
        )

    if read.confidence < settings.ocr_min_confidence:
        note = "This date was not read clearly enough to compare."
        return result(Match.UNAVAILABLE, note, False)
    if reference is None:
        return result(Match.UNAVAILABLE, "There is no recorded date to compare with.")
    if same_date(read, reference):
        return result(Match.EXACT, "The same as the record.")
    if _may_miss_a_digit(read, reference):
        note = "Different from the record, but the first digit may not have been read."
        return result(Match.PARTIAL, note)
    if is_certain(read):
        return result(Match.CONFLICTING, "Different from the record.")
    note = "Different from the record, but it is not certain which date this is."
    return result(Match.PARTIAL, note)


def _may_miss_a_digit(read: DateField, reference: date) -> bool:
    """ "1/26" is what is left of "11/26" when one digit is not read."""
    first = re.match(r"\d(?=\s*[./\-])", read.raw)
    return bool(
        first
        and read.month_only
        and read.value.year == reference.year
        and reference.month >= 10
        and first[0] in str(reference.month)
    )


def same_date(read: DateField, reference: date) -> bool:
    if read.month_only:
        return (read.value.year, read.value.month) == (reference.year, reference.month)
    return read.value == reference


# --- Composition and manufacturer ---------------------------------------------------


def _composition_field(ocr: OcrResult, medicine: Medicine | None, settings: Settings) -> FieldMatch:
    read, reference = ocr.composition, medicine.strength if medicine else None

    def result(status: Match, note: str, readable: bool = True) -> FieldMatch:
        details = (read.confidence, read.source) if read else (None, None)
        raw = read.value if read else None
        return FieldMatch("composition", status, raw, reference, note, readable, *details)

    if read is None:
        return result(Match.UNAVAILABLE, "No composition or strength could be read.", False)
    if read.confidence < settings.ocr_min_confidence:
        return result(Match.UNAVAILABLE, "This was not read clearly enough to compare.", False)
    recorded, printed = doses(reference or ""), doses(read.value)
    if not recorded:
        return result(Match.UNAVAILABLE, "There is no recorded strength to compare with.")
    if not read.labelled:
        # The first strength on a package can be something else, such as "100 ml" of syrup.
        clear = (o.text for o in ocr.lines if o.confidence >= settings.ocr_min_confidence)
        printed |= doses(" ".join(clear))
    if not printed:
        return result(Match.UNAVAILABLE, "There is no strength in it to compare.")
    if recorded <= printed:
        return result(Match.EXACT, "The strength is the same as in the record.")
    status = Match.CONFLICTING if is_certain(read) else Match.PARTIAL
    return result(status, "The strength is different from the record.")


# Words that many company names share, so they say nothing about which company it is.
_COMMON_WORDS = re.compile(
    r"\b(?:pharma\w*|labs?|laborato\w*|health ?care|health|care|life ?sciences?|biotech\w*|"
    r"remedies|therapeutics|drugs|ltd|limited|pvt|private|inc|llc|gmbh|co|company|corp\w*|"
    r"india|sample|the|and)\b"
)


def _company(text: str) -> str:
    words = " ".join(re.findall(r"[a-z0-9]+", text.lower()))
    return " ".join(_COMMON_WORDS.sub(" ", words).split())


def _maker_field(ocr: OcrResult, medicine: Medicine | None, settings: Settings) -> FieldMatch:
    read, reference = ocr.manufacturer, medicine.manufacturer if medicine else None

    def result(status: Match, note: str, readable: bool = True) -> FieldMatch:
        details = (read.confidence, read.source) if read else (None, None)
        raw = read.value if read else None
        return FieldMatch("manufacturer", status, raw, reference, note, readable, *details)

    if read is None:
        return result(Match.UNAVAILABLE, "No manufacturer could be read.", False)
    if read.confidence < settings.ocr_min_confidence:
        return result(Match.UNAVAILABLE, "This was not read clearly enough to compare.", False)
    if reference is None:
        return result(Match.UNAVAILABLE, "There is no recorded manufacturer to compare with.")
    # One company often makes a medicine and another sells it. Either may be in the record.
    printed = [read.value] if read.source == "typed" else [read.value, *ocr.companies]
    printed = [company for name in printed if (company := _company(name))]
    if not printed:
        return result(Match.UNAVAILABLE, "Only a general word was read, such as “Pharma”.", False)
    score = max(fuzz.ratio(name, _company(reference) or reference.lower()) for name in printed)
    if score >= settings.maker_same_score:
        return result(Match.EXACT, "The same company as in the record.")
    if score >= settings.maker_partial_score:
        return result(Match.PARTIAL, f"Possible misspelling of {reference}.")
    if is_certain(read):
        return result(Match.CONFLICTING, "The record names another manufacturer.")
    note = "The record names another company. This one may be the seller, not the maker."
    return result(Match.PARTIAL, note)
