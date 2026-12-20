"""Reads text from a photo and picks out the name, batch number and dates.

The engine is chosen with OCR_ENGINE. Each engine is one function returning text lines, so
another can be added without touching the parsing.
"""

import calendar
import logging
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date
from functools import lru_cache

import numpy as np

from app.config import Settings

logger = logging.getLogger("mediguard")


_NARROW, _WIDE = frozenset(" .,:;'|!iIjlt1()[]-"), frozenset("MWmw@%")


def _width(text: str) -> float:
    """About how wide the text is printed, in digits. The reader only locates whole lines."""
    total = 0.0
    for character in text:
        if character in _NARROW:
            total += 0.55
        elif character in _WIDE:
            total += 1.5
        else:
            total += 1.2 if character.isupper() else 1.0
    return total


Point = tuple[float, float]
Area = tuple[Point, ...]  # four corners, or empty when not known


@dataclass(frozen=True)
class TextLine:
    text: str
    confidence: float
    left: float
    top: float
    right: float
    bottom: float
    # The four corners, clockwise from the top left. Print in a photo is seldom level.
    corners: tuple[Point, ...] = ()

    def part(self, start: int, end: int) -> Area:
        """The corners of some characters of this line, from how wide letters usually are."""
        corners = self.corners or (
            (self.left, self.top),
            (self.right, self.top),
            (self.right, self.bottom),
            (self.left, self.bottom),
        )
        top_left, top_right, bottom_right, bottom_left = corners
        whole = _width(self.text) or 1
        first, last = (_width(self.text[:position]) / whole for position in (start, end))

        def along(a: Point, b: Point, share: float) -> Point:
            return (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share)

        return (
            along(top_left, top_right, first),
            along(top_left, top_right, last),
            along(bottom_left, bottom_right, last),
            along(bottom_left, bottom_right, first),
        )

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def middle(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass(frozen=True)
class Field:
    """A value as printed, and as understood."""

    raw: str
    value: str
    confidence: float
    area: Area = ()  # where it is in the photo, in pixels


@dataclass(frozen=True)
class DateField:
    raw: str
    value: date
    confidence: float
    # Most packages print only month and year. Comparisons then ignore the day.
    month_only: bool
    area: Area = ()


@dataclass(frozen=True)
class OcrResult:
    lines: tuple[TextLine, ...]
    batch_number: Field | None
    manufacturing_date: DateField | None
    expiry_date: DateField | None

    @property
    def name_candidates(self) -> tuple[TextLine, ...]:
        """Lines that could be the medicine name, largest print first."""
        return tuple(
            sorted(
                (line for line in self.lines if _could_be_a_name(line.text)),
                key=lambda line: line.height,
                reverse=True,
            )
        )

    def to_dict(self) -> dict:
        return {
            "lines": [
                {"text": line.text, "confidence": round(line.confidence, 3)} for line in self.lines
            ],
            **{
                name: _as_dict(value) if value else None
                for name, value in (
                    ("batch_number", self.batch_number),
                    ("manufacturing_date", self.manufacturing_date),
                    ("expiry_date", self.expiry_date),
                )
            },
        }


def _as_dict(field: Field | DateField) -> dict:
    values = asdict(field) | {"value": str(field.value)}
    del values["area"]  # saved with the comparison, as a share of the photo's size
    return values


# --- Engines -----------------------------------------------------------------


@lru_cache(maxsize=1)
def _rapidocr():
    import onnxruntime
    from rapidocr import RapidOCR

    # Photos are private, so the library may not report anything about how it is used.
    onnxruntime.disable_telemetry_events()
    return RapidOCR(params={"Global.log_level": "error"})


def _read_with_rapidocr(pixels: np.ndarray) -> list[TextLine]:
    result = _rapidocr()(pixels[:, :, ::-1])
    if result.boxes is None or result.txts is None:
        return []
    return [
        _line(text, score, box)
        for box, text, score in zip(result.boxes, result.txts, result.scores, strict=True)
    ]


@lru_cache(maxsize=1)
def _easyocr():
    import easyocr

    return easyocr.Reader(["en"], gpu=False, verbose=False)


def _read_with_easyocr(pixels: np.ndarray) -> list[TextLine]:
    return [_line(text, score, box) for box, text, score in _easyocr().readtext(pixels)]


def _read_with_tesseract(pixels: np.ndarray) -> list[TextLine]:
    import pytesseract

    data = pytesseract.image_to_data(pixels, output_type=pytesseract.Output.DICT)
    lines: dict[tuple, list[int]] = {}
    for i, text in enumerate(data["text"]):
        if text.strip() and float(data["conf"][i]) >= 0:
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            lines.setdefault(key, []).append(i)
    return [
        TextLine(
            text=" ".join(data["text"][i] for i in words),
            confidence=sum(float(data["conf"][i]) for i in words) / len(words) / 100,
            left=min(data["left"][i] for i in words),
            top=min(data["top"][i] for i in words),
            right=max(data["left"][i] + data["width"][i] for i in words),
            bottom=max(data["top"][i] + data["height"][i] for i in words),
        )
        for words in lines.values()
    ]


ENGINES: dict[str, Callable[[np.ndarray], list[TextLine]]] = {
    "rapidocr": _read_with_rapidocr,
    "easyocr": _read_with_easyocr,
    "tesseract": _read_with_tesseract,
}


def _line(text: str, score: float, box) -> TextLine:
    corners = tuple((float(x), float(y)) for x, y in box)
    xs, ys = zip(*corners, strict=True)
    bounds = (min(xs), min(ys), max(xs), max(ys))
    return TextLine(str(text).strip(), float(score), *bounds, corners if len(corners) == 4 else ())


def read_package(
    pixels: np.ndarray, settings: Settings, *, origin: Point = (0, 0), scale: float = 1
) -> OcrResult:
    """`origin` and `scale` say where an enlarged cut-out sits, so positions fit the whole photo."""
    lines = ENGINES[settings.ocr_engine](pixels)
    if origin != (0, 0) or scale != 1:
        lines = [_moved(line, origin, scale) for line in lines]
    return parse_fields(lines)


def _moved(line: TextLine, origin: Point, scale: float) -> TextLine:
    def move(x: float, y: float) -> Point:
        return (x / scale + origin[0], y / scale + origin[1])

    left, top = move(line.left, line.top)
    right, bottom = move(line.right, line.bottom)
    corners = tuple(move(*corner) for corner in line.corners)
    return TextLine(line.text, line.confidence, left, top, right, bottom, corners)


# --- Picking out the fields ---------------------------------------------------

_BATCH_LABEL = re.compile(
    r"(?<![A-Z])(?:BATCH|BTCH|LOTTO|LOT|B\s*[./]\s*N(?:O|0)?|BN)(?![A-Z]{2})"
    r"\s*(?:N(?:O|0|UMBER|UM)?\b)?\s*[.:#\-]*\s*",
    re.IGNORECASE,
)
_MADE_LABEL = re.compile(
    r"(?<![A-Z])(?:MFG|MFD|MANUFACTURED|MANUFACTURING|MANUF|PROD|PRODUCED)"
    r"(?:\s*\.?\s*(?:DATE|DT|ON))?\s*[.:\-]*\s*",
    re.IGNORECASE,
)
_EXPIRY_LABEL = re.compile(
    r"(?<![A-Z])(?:EXPIRY|EXPIRES|EXPIRATION|EXP|USE\s*(?:BEFORE|BY)|BEST\s*BEFORE|SCADENZA|SCAD)"
    r"(?:\s*\.?\s*(?:DATE|DT|ON))?\s*[.:\-]*\s*",
    re.IGNORECASE,
)
_ANY_LABEL = re.compile(
    "|".join(p.pattern for p in (_BATCH_LABEL, _MADE_LABEL, _EXPIRY_LABEL)), re.IGNORECASE
)

_MONTHS = {name.upper(): number for number, name in enumerate(calendar.month_abbr) if name}
_SEPARATOR = r"\s*[/.\- ]\s*"
_DATE_PATTERNS = (
    # 2028-02-29
    ("ymd", re.compile(rf"(?<!\d)(20\d\d){_SEPARATOR}(\d{{1,2}}){_SEPARATOR}(\d{{1,2}})(?!\d)")),
    # 29/02/2028, 29/02/28
    (
        "dmy",
        re.compile(rf"(?<!\d)(\d{{1,2}}){_SEPARATOR}(\d{{1,2}}){_SEPARATOR}(20\d\d|\d\d)(?!\d)"),
    ),
    # 29 FEB 2028
    (
        "dby",
        re.compile(r"(?<!\d)(\d{1,2})[\s/.\-]*([A-Z]{3})[A-Z]*[\s/.\-]*(20\d\d|\d\d)(?!\d)", re.I),
    ),
    # 2028-02
    ("ym", re.compile(rf"(?<!\d)(20\d\d){_SEPARATOR}(\d{{1,2}})(?!\d)")),
    # 02/2028, 02/28
    ("my", re.compile(rf"(?<!\d)(\d{{1,2}}){_SEPARATOR}(20\d\d|\d\d)(?!\d)")),
    # FEB 2028, FEB.28
    ("by", re.compile(r"(?<![A-Z])([A-Z]{3})[A-Z]*[\s/.\-]*(20\d\d|\d\d)(?!\d)", re.I)),
)
# Letters that text reading commonly returns in place of digits.
_AS_DIGITS = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "|": "1"})


def parse_date(text: str, *, end_of_month: bool) -> tuple[str, date, bool] | None:
    """(text as printed, date, month_only), or None.

    "02/2028" means the whole month. An expiry date is then its last day and a
    manufacturing date its first. Day comes before month, as printed in India and Europe.
    """
    fixed = re.sub(
        r"(?<=[\d/.\-])[OoIl|](?=[\d/.\-]|$)|(?<![A-Za-z])[OoIl|](?=\d)",
        lambda m: m.group().translate(_AS_DIGITS),
        text,
    )
    for kind, pattern in _DATE_PATTERNS:
        for match in pattern.finditer(fixed):
            parts = dict(zip(kind, match.groups(), strict=True))
            month = _MONTHS.get(parts["b"].upper(), 0) if "b" in parts else int(parts["m"])
            year = int(parts["y"])
            year += 2000 if year < 100 else 0
            if not (1 <= month <= 12 and 2000 <= year <= 2060):
                continue
            last = calendar.monthrange(year, month)[1]
            day = int(parts["d"]) if "d" in parts else (last if end_of_month else 1)
            if 1 <= day <= last:
                return match.group().strip(), date(year, month, day), "d" not in parts
    return None


def parse_fields(lines: list[TextLine]) -> OcrResult:
    ordered = sorted(lines, key=lambda line: (line.middle, line.left))
    made = _find_date(ordered, _MADE_LABEL, end_of_month=False)
    expires = _find_date(ordered, _EXPIRY_LABEL, end_of_month=True)
    return OcrResult(tuple(ordered), _find_batch(ordered), made, expires)


def _values_for(lines: list[TextLine], label: re.Pattern):
    """(text, confidence, line, start in that line) for each text that could belong to a label.

    The value is after the label on the same line, or on the line to its right or below.
    """
    for line in lines:
        for match in label.finditer(line.text):
            rest = line.text[match.end() :]
            following = _ANY_LABEL.search(rest)
            own = rest[: following.start()] if following else rest
            if own.strip():
                yield own, line.confidence, line, match.end()
            elif following is None:
                for neighbour in _neighbours(line, lines):
                    if not _ANY_LABEL.match(neighbour.text):
                        sure = min(line.confidence, neighbour.confidence)
                        yield neighbour.text, sure, neighbour, 0


def _neighbours(line: TextLine, lines: list[TextLine]) -> list[TextLine]:
    right = [
        other
        for other in lines
        if other is not line
        and abs(other.middle - line.middle) < 0.6 * line.height
        and 0 <= other.left - line.right < 8 * line.height
    ]
    below = [
        other
        for other in lines
        if 0 < other.top - line.top < 2.5 * line.height
        and other.left < line.right
        and other.right > line.left
        and other not in right
    ]
    return sorted(right, key=lambda o: o.left)[:1] + sorted(below, key=lambda o: o.top)[:1]


def _find_date(lines: list[TextLine], label: re.Pattern, *, end_of_month: bool) -> DateField | None:
    for text, confidence, line, start in _values_for(lines, label):
        found = parse_date(text, end_of_month=end_of_month)
        if found:
            raw, value, month_only = found
            start += max(0, text.find(raw))
            area = line.part(start, start + len(raw))
            return DateField(raw, value, confidence, month_only, area)
    return None


def _find_batch(lines: list[TextLine]) -> Field | None:
    for text, confidence, line, start in _values_for(lines, _BATCH_LABEL):
        match = re.match(r"[\s.:#\-]*([A-Z0-9][A-Z0-9/\-]{2,24})", text, re.IGNORECASE)
        # A batch number always has a digit. This skips words such as "BATCH SIZE".
        if match and re.search(r"\d", match.group(1)):
            raw = match.group(1).rstrip("-/")
            start += match.start(1)
            return Field(raw, normalize_batch(raw), confidence, line.part(start, start + len(raw)))
    return None


def normalize_batch(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


_NOT_A_NAME = re.compile(
    r"\b(?:STORE|KEEP|DOSAGE|WARNING|SCHEDULE|PRESCRIPTION|MARKETED|MANUFACTURED BY|PHARMA|"
    r"LABORATOR\w*|LTD|LIMITED|INC|WWW|M\.?R\.?P)\b",
    re.IGNORECASE,
)
# Often printed on the same line as the name, but not part of it.
DESCRIPTIONS = re.compile(
    r"\b(?:TABLETS?|TABS?|CAPSULES?|CAPS?|IP|BP|USP|MG|MCG|ML)\b", re.IGNORECASE
)


def _could_be_a_name(text: str) -> bool:
    letters = sum(character.isalpha() for character in DESCRIPTIONS.sub("", text))
    return letters >= 3 and not _ANY_LABEL.match(text) and not _NOT_A_NAME.search(text)
