"""Says which medicine in the central records a package is, for the price comparison and the expert
review. It has no influence on the result of the check, so it may use all records, also those
without batches. Only an exact name counts: a similar one could be another medicine.
"""

import re
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import Medicine
from app.services.matching import Match, MatchResult, name_lines, normalize_name
from app.services.parsing import OcrResult

LISTED = (
    "This name is in the medicine list, but there are no batch records to compare the package with."
)


def identify(
    db: Session, text: OcrResult, match: MatchResult, settings: Settings
) -> Medicine | None:
    if match.batch:
        return match.batch.medicine
    if match.medicine and match.status("medicine_name") is Match.EXACT:
        return match.medicine
    lines, _source = name_lines(text)
    read = [normalize_name(line.text) for line in lines if _clear(line, settings)]
    everything = normalize_name(
        " ".join(line.text for line in text.lines if _clear(line, settings))
    )
    if text.composition:
        everything += " " + normalize_name(text.composition.value)
    strengths = set(re.findall(r"(\d+(?:\.\d+)?) (?:mg|mcg|g|ml|iu)\b", everything))
    found = [m for m in db.scalars(select(Medicine)) if _is_named(m, read, strengths)]
    if len(found) > 1 and text.manufacturer:
        maker = normalize_name(text.manufacturer.value)
        found = [m for m in found if normalize_name(m.manufacturer) == maker] or found
    # Two products of the same name could be two different medicines. Then nobody can say.
    return found[0] if len(found) == 1 else None


def _clear(line, settings: Settings) -> bool:
    return line.confidence >= settings.ocr_min_confidence


def _is_named(medicine: Medicine, lines: list[str], strengths: set[str]) -> bool:
    """The printed line is the recorded name: with its strength, or with the strength elsewhere on
    the package."""
    for name in {medicine.medicine_name, medicine.brand_name}:
        reference = normalize_name(name or "")
        if not reference:
            continue
        own = set(re.findall(r"\b\d+(?:\.\d+)?\b", reference))
        needed = own or set(re.findall(r"\d+(?:\.\d+)?", medicine.strength or ""))
        words = " ".join(word for word in reference.split() if not word[0].isdigit())
        for line in lines:
            printed = set(re.findall(r"\b\d+(?:\.\d+)?\b", line))
            plain = re.sub(r"\b(?:mg|mcg|g|ml|iu|tablets?|capsules?|ip|bp|usp)\b", " ", line)
            plain = " ".join(word for word in plain.split() if not word[0].isdigit())
            if plain == words and needed and needed <= (printed | strengths):
                return True
    return False


def with_note(match: MatchResult, medicine: Medicine | None) -> MatchResult:
    """The records do know the name, so the result must not say that they do not."""
    if medicine is None or match.status("medicine_name") is not Match.UNAVAILABLE:
        return match
    fields = tuple(
        replace(item, note=LISTED) if item.field == "medicine_name" and item.readable else item
        for item in match.fields
    )
    return replace(match, fields=fields)
