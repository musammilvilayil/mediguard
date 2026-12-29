"""Reads what is in a medicine code: GS1 element strings, GS1 Digital Links and labelled text.

GS1 numbers the parts of a code ("application identifiers"): 01 is the product, 10 the batch, 11
and 17 the production and expiry date, 21 the serial number.
"""

import calendar
import json
import re
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from urllib.parse import parse_qs, unquote, urlsplit

from app.services.parsing import parse_date

GS1, DIGITAL_LINK, STRUCTURED, OTHER = "GS1", "GS1_DIGITAL_LINK", "STRUCTURED_TEXT", "OTHER"
SEPARATOR = "\x1d"  # ends a part of variable length
_FIXED = {
    "00": 18, "01": 14, "02": 14, "11": 6, "12": 6, "13": 6, "15": 6, "16": 6, "17": 6, "20": 2,
}  # fmt: skip
_VARIABLE = {"10", "21", "22", "30", "37"}
_LONG = re.compile(r"^(24[01]|25[01]|71[0-9]|400|7003|8008|9[0-9])")
_SYMBOLOGY = re.compile(r"^\](d2|Q3|C1|e0)")
_HUMAN = re.compile(r"\((\d{2,4})\)\s*([^()]*)")

_LABELS = {
    "gtin": r"gtin|upic|upid|(?:unique )?product (?:identification )?code",
    "generic_name": (
        r"(?:proper (?:and|&) )?generic(?: name)?(?: of the drug)?|proper name|composition|salt"
    ),
    "brand_name": r"brand(?: name)?",
    "medicine_name": r"medicine(?: name)?|product(?: name)?|drug(?: name)?|name",
    "manufacturer": (
        r"(?:name (?:and|&) address of )?(?:the )?manufacturer(?: name)?(?: (?:and|&) address)?|"
        r"mfr|(?:mfd|mfg|manufactured|made) by|company"
    ),
    "batch_number": r"batch(?: ?(?:no|number|num))?|lot(?: ?(?:no|number))?|b ?no|bn",
    "manufacturing_date": (
        r"date of manufactur(?:e|ing)|manufactur(?:e|ing) date|mfg(?: ?(?:date|dt))?|mfd"
    ),
    "expiry_date": r"date of expiry|expiry(?: date)?|exp(?: ?(?:date|dt))?|use before",
    "serial_number": r"serial(?: ?(?:no|number))?|s ?no|sn",
    "strength": r"strength",
    "dosage_form": r"dosage form|form",
    "licence_number": r"(?:manufacturing |mfg )?lic(?:ence|ense)?(?: ?(?:no|number))?",
}
_LABEL = {
    name: re.compile(rf"^(?:{pattern})\.?$", re.IGNORECASE) for name, pattern in _LABELS.items()
}


@dataclass(frozen=True)
class Decoded:
    """What one code says. Empty fields are not in the code."""

    content: str
    format: str
    gtin: str | None = None
    batch_number: str | None = None
    serial_number: str | None = None
    manufacturing_date: date | None = None
    expiry_date: date | None = None
    medicine_name: str | None = None
    brand_name: str | None = None
    generic_name: str | None = None
    manufacturer: str | None = None
    strength: str | None = None
    dosage_form: str | None = None
    licence_number: str | None = None
    problems: tuple[str, ...] = ()

    @property
    def about_a_medicine(self) -> bool:
        return self.format != OTHER


def check_digit(digits: str) -> str:
    """The last digit of a GTIN, from the ones before it."""
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digits)))
    return str(-total % 10)


def normal_gtin(text: str) -> str | None:
    """14 digits, or None when the length or the check digit is wrong."""
    digits = re.sub(r"[\s-]", "", text)
    if not digits.isdigit() or len(digits) not in (8, 12, 13, 14):
        return None
    if digits[-1] != check_digit(digits[:-1]):
        return None
    return digits.zfill(14)


def code_key(
    gtin: str | None, batch: str | None, serial: str | None, text: str | None = None
) -> str:
    """Identifies one registered code."""
    if gtin:
        plain = re.sub(r"[^A-Z0-9]", "", (batch or "").upper())
        return f"{gtin}|{plain}|{(serial or '').strip().upper()}"
    return f"text|{' '.join((text or '').split())}"[:255]


def decode(content: str) -> Decoded:
    """Never fails. What cannot be understood has the format OTHER."""
    text = content.strip()
    for read in (_digital_link, _element_string, _structured):
        found = read(text)
        if found:
            return found
    return Decoded(text, OTHER)


def _gs1_date(text: str) -> date | None:
    """YYMMDD. Day 00 means the end of the month."""
    if not re.fullmatch(r"\d{6}", text):
        return None
    now = datetime.now(UTC).year
    year = now // 100 * 100 + int(text[:2])
    # The rule of GS1: at most 50 years ahead and 49 years back.
    year += -100 if year - now > 50 else 100 if now - year > 49 else 0
    month, day = int(text[2:4]), int(text[4:])
    if not 1 <= month <= 12:
        return None
    last = calendar.monthrange(year, month)[1]
    return date(year, month, day or last) if day <= last else None


def _from_parts(content: str, kind: str, parts: dict[str, str]) -> Decoded | None:
    if "01" not in parts:
        return None
    problems = []
    gtin = normal_gtin(parts["01"])
    if gtin is None:
        problems.append("The product number (GTIN) in the code has a wrong check digit.")
    days = {}
    for part, name in (("11", "production"), ("17", "expiry")):
        days[part] = _gs1_date(parts[part]) if part in parts else None
        if part in parts and days[part] is None:
            problems.append(f"The {name} date in the code is not a date.")
    return Decoded(
        content,
        kind,
        gtin=gtin,
        batch_number=parts.get("10"),
        serial_number=parts.get("21"),
        manufacturing_date=days["11"],
        expiry_date=days["17"],
        problems=tuple(problems),
    )


def _element_string(text: str) -> Decoded | None:
    human = _HUMAN.findall(text)
    if human and text.lstrip().startswith("("):
        return _from_parts(text, GS1, {part: value.strip() for part, value in human})
    raw = _SYMBOLOGY.sub("", text).lstrip(SEPARATOR)
    # A digit string alone could be anything, so the product number has to come first.
    if not re.match(r"^01\d{14}", raw):
        return None
    parts: dict[str, str] = {}
    while raw:
        part = raw[:2]
        if part in _FIXED:
            value, raw = raw[2 : 2 + _FIXED[part]], raw[2 + _FIXED[part] :]
        elif part in _VARIABLE:
            value, _, raw = raw[2:].partition(SEPARATOR)
        elif found := _LONG.match(raw):
            part = found[0]
            value, _, raw = raw[len(part) :].partition(SEPARATOR)
        else:
            break
        parts.setdefault(part, value)
        raw = raw.lstrip(SEPARATOR)
    return _from_parts(text, GS1, parts)


def _digital_link(text: str) -> Decoded | None:
    if not re.match(r"^https?://", text, re.IGNORECASE):
        return None
    try:
        address = urlsplit(text)
    except ValueError:
        return None
    steps = [unquote(step) for step in address.path.split("/") if step]
    if "01" not in steps and "gtin" not in steps:
        return None
    start = steps.index("01") if "01" in steps else steps.index("gtin")
    names = {"gtin": "01", "lot": "10", "ser": "21"}
    pairs = zip(steps[start::2], steps[start + 1 :: 2], strict=False)
    parts = {names.get(name, name): value for name, value in pairs}
    for name, values in parse_qs(address.query).items():
        parts.setdefault({"exp": "17"}.get(name, name), values[0])
    return _from_parts(text, DIGITAL_LINK, parts)


def _structured(text: str) -> Decoded | None:
    """ "Batch No: X; Exp: 02/2028", one label on each line, or JSON."""
    found: dict[str, str] = {}
    for label, value in _labelled(text):
        name = next((n for n, pattern in _LABEL.items() if pattern.match(label)), None)
        if name and value and name not in found:
            found[name] = value[:255]
    # One label alone, such as "Name", is in many codes that have nothing to do with a medicine.
    if len(found) < 2 or not found.keys() & {"batch_number", "gtin", "expiry_date"}:
        return None
    problems = []
    result = Decoded(text, STRUCTURED)
    if "gtin" in found:
        gtin = normal_gtin(found.pop("gtin"))
        if gtin is None:
            problems.append("The product number in the code is not a valid GTIN.")
        result = replace(result, gtin=gtin)
    for name, end in (("manufacturing_date", False), ("expiry_date", True)):
        if name in found:
            day = _printed_date(found.pop(name), end)
            if day is None:
                problems.append(f"The {name.replace('_', ' ')} in the code cannot be read.")
            result = replace(result, **{name: day})
    return replace(result, **found, problems=tuple(problems))


def _labelled(text: str) -> list[tuple[str, str]]:
    if text.startswith("{"):
        try:
            values = json.loads(text)
        except ValueError:
            return []
        if not isinstance(values, dict):
            return []
        return [
            (str(name).replace("_", " ").strip(), str(value).strip())
            for name, value in values.items()
            if isinstance(value, str | int | float)
        ]
    pairs = []
    # A comma only separates when a new label follows: addresses have commas too.
    for part in re.split(r"[\r\n;|]+|,\s*(?=[A-Za-z][A-Za-z ./]{0,30}\s*[:=])", text):
        label, separator, value = re.sub(r"^\d+[.)]\s*", "", part.strip()).partition(":")
        if not separator:
            label, separator, value = part.partition("=")
        if separator:
            pairs.append((label.strip(), value.strip()))
    return pairs


def _printed_date(text: str, end_of_month: bool) -> date | None:
    found = parse_date(text, end_of_month=end_of_month)
    return found[1] if found else None


def as_element_string(
    gtin: str, batch: str | None = None, expiry: date | None = None, serial: str | None = None
) -> str:
    """How GS1 writes it for people: (01)09520000000019(17)280229(10)SMP2401A."""
    text = f"(01){gtin}"
    if expiry:
        text += f"(17){expiry:%y%m%d}"
    if batch:
        text += f"(10){batch}"
    return text + (f"(21){serial}" if serial else "")
