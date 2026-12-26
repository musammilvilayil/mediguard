"""Finds the details of a package in lines of text. Plain rules, so every result can be explained.

A value next to its label ("EXP 02/2028") is certain about what it is. Without a label the app
guesses from the kind of value. Guesses are marked with `labelled=False`, and a guess that
differs from a record never makes a package suspicious.
"""

import calendar
import re
from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import date
from math import dist

Point = tuple[float, float]
Area = tuple[Point, ...]  # four corners, or empty when not known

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

    def cut(self, start: int, end: int) -> "TextLine":
        """Some characters of this line as a line of their own, with their own place."""
        corners = self.part(start, end)
        xs, ys = zip(*corners, strict=True)
        bounds = (min(xs), min(ys), max(xs), max(ys))
        return TextLine(self.text[start:end], self.confidence, *bounds, corners)

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def print_height(self) -> float:
        """How tall the letters are. A long slanted line has a tall box, but not large print."""
        if not self.corners:
            return self.height
        top_left, top_right, _, bottom_left = self.corners
        return min(dist(top_left, bottom_left), dist(top_left, top_right))

    @property
    def middle(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def center(self) -> Point:
        return ((self.left + self.right) / 2, self.middle)


@dataclass(frozen=True)
class Field:
    """A value as printed, and as understood."""

    raw: str
    value: str
    confidence: float
    area: Area = ()  # where it is in the photo, in pixels
    labelled: bool = True
    # "photo", "qr", "ai" (read by Gemini) or "typed" (by the person checking)
    source: str = "photo"


@dataclass(frozen=True)
class DateField:
    raw: str
    value: date
    confidence: float
    # Most packages print only month and year. Comparisons then ignore the day.
    month_only: bool
    area: Area = ()
    labelled: bool = True
    source: str = "photo"


FIELDS = (
    "medicine_name",
    "composition",
    "batch_number",
    "manufacturer",
    "manufacturing_date",
    "expiry_date",
)


@dataclass(frozen=True)
class OcrResult:
    lines: tuple[TextLine, ...]
    batch_number: Field | None
    manufacturing_date: DateField | None
    expiry_date: DateField | None
    medicine_name: Field | None = None
    composition: Field | None = None
    manufacturer: Field | None = None
    # False when no text reader is installed, which is not the same as a package without print.
    available: bool = True

    @property
    def name_candidates(self) -> tuple[TextLine, ...]:
        """Lines that could be the medicine name, the most likely one first."""
        return name_candidates(self.lines)

    @property
    def companies(self) -> tuple[str, ...]:
        """Everything that looks like a company name."""
        found = [line.text for line in self.lines if _COMPANY.search(line.text)]
        return (*found, *([self.manufacturer.value] if self.manufacturer else []))

    @property
    def mean_confidence(self) -> float | None:
        if not self.lines:
            return None
        return sum(line.confidence for line in self.lines) / len(self.lines)

    def to_dict(self) -> dict:
        return {
            "lines": [
                {"text": line.text, "confidence": round(line.confidence, 3)} for line in self.lines
            ],
            "mean_confidence": round(self.mean_confidence, 3) if self.lines else None,
            **{name: _as_dict(getattr(self, name)) for name in FIELDS},
        }


def _as_dict(field: Field | DateField | None) -> dict | None:
    if field is None:
        return None
    values = asdict(field) | {"value": str(field.value)}
    del values["area"]  # saved with the comparison, as a share of the photo's size
    return values


# --- Labels -------------------------------------------------------------------

_BATCH_LABEL = re.compile(
    # "B.MO" is "B.NO" as text reading often returns it. "Ch.-B." is German.
    r"(?<![A-Z])(?:BATCH|BTCH|LOTTO|LOT|B\s*[./]\s*(?:N(?:O|0)?|M[O0])|BN"
    r"|CH\s*\.\s*-?\s*B(?:EZ)?|CHARGEN?\s*-?\s*(?:BEZ|NR|(?=:)))(?![A-Z]{2})"
    # "Lot N°25004" has no space before the number, so the sign itself ends the label.
    r"\s*(?:N[°º]|N(?-i:o)(?=\d)|N(?:O|0|UMBER|UM)?\b)?\s*[.:#\-]*\s*",
    re.IGNORECASE,
)
_MADE_LABEL = re.compile(
    # "Fab:" is French. It needs its colon, because "Fabriqué par" names the maker.
    r"(?<![A-Z])(?:MFG|M[FP]D|MANUFACTURED|MANUFACTURING|MANUF|PROD|PRODUCED"
    r"|FAB(?=\s*[.:])|MAN(?=\s*\.?\s*DATE))"
    r"(?:\s*\.?\s*(?:DATE|DT|ON))?\s*[.:\-]*\s*",
    re.IGNORECASE,
)
_EXPIRY_LABEL = re.compile(
    r"(?<![A-Z])(?:EXPIRY|EXPIRES|EXPIRATION|EXP|USE\s*(?:BEFORE|BY)|BEST\s*BEFORE|SCADENZA|SCAD"
    r"|VERW(?:ENDBAR)?\s*\.?\s*BIS"
    # French: "Per:" is often read as "Pcr:", and "A Util. av:" as "A UuLav:".
    r"|P[EC]R(?=\s*[.:]\s*\d)|P[EÉ]REMPTION|(?:A\s*)?[UV]\w{0,4}\s*\.?\s*AV(?=\s*[.:]))"
    r"(?:\s*\.?\s*(?:DATE|DT|ON))?\s*[.:\-]*\s*",
    re.IGNORECASE,
)
_ANY_LABEL = re.compile(
    "|".join(p.pattern for p in (_BATCH_LABEL, _MADE_LABEL, _EXPIRY_LABEL)), re.IGNORECASE
)
_NAME_LABEL = re.compile(
    r"^\W*(?:(?:MEDICINE|PRODUCT|BRAND|DRUG)(?:\s+NAME)?|NAME)\s*[:\-]\s*(?=\w)", re.IGNORECASE
)
_COMPOSITION_LABEL = re.compile(
    r"^\W*(?:COMPOSITION(?:\s*/\s*STRENGTH)?|STRENGTH)\s*[:\-]\s*(?=\w)", re.IGNORECASE
)
# "by" tells a company apart from a date: "Mfg by X" and "Mfg 03/2025".
_MAKER_LABEL = re.compile(
    r"(?<![A-Z])(?:(?P<sold>(?:MARKETED|MKTD|MKT|DISTRIBUTED)\s*\.?\s*BY|(?:MIT)?VERTRIEB(?=\s*:))"
    r"|(?:MFG|MFD|MANUFACTURED|MANUF|MADE|PRODUCED)\s*\.?\s*BY"
    r"|(?:MFR|MANUFACTURER|COMPANY)(?:\s+NAME)?(?=\s*[:.\-]))\s*[:.\-]*\s*",
    re.IGNORECASE,
)
_COMPANY = re.compile(
    r"\b(?:PHARMA\w*|LABS?|LABORATO\w*|HEALTH\s?CARE|LIFE\s?SCIENCES?|BIOTECH\w*|REMEDIES|"
    r"THERAPEUTICS|LTD|LIMITED|PVT|INC|LLC|GMBH|S\.?P\.?A)\b",
    re.IGNORECASE,
)

_DOSE = r"\d+(?:[.,]\d+)?\s*(?:MCG|MG|ML|IU|G|%)(?![A-Z])"
_DOSES = rf"{_DOSE}(?:\s*[/+]\s*{_DOSE})*"
_FORM = (
    r"(?:TABLETS?|TABS?|CAPSULES?|CAPS?|SYRUP|CREAM|GEL|OINTMENT|INJECTION|DROPS|SUSPENSION|"
    r"SOLUTION|INHALER|LOTION|SACHETS?|IP|BP|USP)"
)
_DOSE_TOKEN = re.compile(_DOSES, re.IGNORECASE)
_DOSE_LINE = re.compile(rf"\W*{_DOSES}(?:\W|{_FORM}\b|(?:FILM|COATED|ORAL)\b)*", re.IGNORECASE)
_TRAILING = re.compile(rf"(?:\s+(?:{_DOSES}|{_FORM}\b)\W*)+$", re.IGNORECASE)
# Not a batch number, although it has letters and digits: "500MG", "10TABLETS", "10X15".
# "BT/30" and "BTE/40" are French for a box of so many.
_NOT_A_BATCH = re.compile(
    rf"\d+(?:[.,]\d+)?(?:MCG|MG|ML|IU|GM|G|KG|CM|MM|S|{_FORM}|X\d+\w*)|B(?:TE?)?/\d+",
    re.IGNORECASE,
)
# Codes that are never a batch number unless a label says so: "WELSET-650" is a brand with its
# strength, "D-89150 Laichingen" a postcode with its town.
_BRAND_OR_PLACE = re.compile(
    r"[A-Z]{4,}-?(?:1|2|3|4|5|8|10|16|20|25|40|50|75|80|100|120|125|150|200|250|300|325|400|500|600|625|650"
    r"|750|800|850|1000)"
    r"(?![A-Z0-9])|[A-Z]{1,2}-\d{4,5}\s+[A-Z][a-z]",
)
_PRICE_OR_LICENCE = re.compile(
    r"M\.?\s?R\.?\s?P|\bRS\b|₹|€|\$|PRICE|LIC(?:EN[CS]E)?\b|M\.?\s?L\.?\s?NO|REG\.?\s?NO|WWW|@|"
    r"\bTEL\b|\bPIN\b",
    re.IGNORECASE,
)

# --- Dates --------------------------------------------------------------------

_MONTHS = {name.upper(): number for number, name in enumerate(calendar.month_abbr) if name}
_MONTHS |= {"FEV": 2, "AVR": 4, "MAI": 5, "JUIN": 6, "JUIL": 7, "AOU": 8}  # French
# Whole month names or their short form, so that "MARKETED 20" is not March 2020.
_MONTH = (
    rf"({'|'.join(_MONTHS)})"
    r"(?:UARY|RUARY|CH|IL|E|Y|UST|TEMBER|T|OBER|EMBER|V|VIER|R|RIER|S|LET|TEMBRE|OBRE|EMBRE)?"
    r"(?![A-Z])"
)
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
        re.compile(rf"(?<!\d)(\d{{1,2}})[\s/.\-]*{_MONTH}[\s/.\-]*(20\d\d|\d\d)(?!\d)", re.I),
    ),
    # 2028-02, but not the middle of "03/2025 02/2028"
    (
        "ym",
        re.compile(rf"(?<!\d)(?<!\d[/.\-])(20\d\d){_SEPARATOR}(\d{{1,2}})(?!\d|[/.\-]\d)"),
    ),
    # 02/2028, 02/28
    ("my", re.compile(rf"(?<!\d)(\d{{1,2}}){_SEPARATOR}(20\d\d|\d\d)(?!\d)")),
    # FEB 2028, FEB.28
    ("by", re.compile(rf"(?<![A-Z]){_MONTH}[\s/.\-]*(20\d\d|\d\d)(?!\d)", re.I)),
)
# Letters that text reading commonly returns in place of digits.
_AS_DIGITS = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "|": "1"})
_WITHOUT_ACCENTS = str.maketrans("ÉéÛû", "EeUu")


def parse_date(text: str, *, end_of_month: bool) -> tuple[str, date, bool] | None:
    """(text as printed, date, month_only), or None.

    "02/2028" means the whole month. An expiry date is then its last day and a
    manufacturing date its first. Day comes before month, as printed in India and Europe,
    unless that is impossible: "02/25/2028" is 25 February.
    """
    fixed = re.sub(
        r"(?<=[\d/.\-])[OoIl|](?=[\d/.\-]|$)|(?<![A-Za-z])[OoIl|](?=\d)",
        lambda m: m.group().translate(_AS_DIGITS),
        text.translate(_WITHOUT_ACCENTS),
    )
    for kind, pattern in _DATE_PATTERNS:
        for match in pattern.finditer(fixed):
            parts = dict(zip(kind, match.groups(), strict=True))
            month = _MONTHS[parts["b"].upper()] if "b" in parts else int(parts["m"])
            day = int(parts["d"]) if "d" in parts else None
            if kind == "dmy" and month > 12 >= day:
                day, month = month, day
            year = int(parts["y"])
            year += 2000 if year < 100 else 0
            if not (1 <= month <= 12 and 2000 <= year <= 2060):
                continue
            last = calendar.monthrange(year, month)[1]
            printed = text[slice(*match.span())].strip()
            if day is None:
                return printed, date(year, month, last if end_of_month else 1), True
            if 1 <= day <= last:
                return printed, date(year, month, day), False
    return None


# --- The fields -----------------------------------------------------------------


def parse_fields(lines: list[TextLine]) -> OcrResult:
    ordered = sorted(lines, key=lambda line: (line.middle, line.left))
    made = _find_date(ordered, _MADE_LABEL, end_of_month=False)
    expires = _find_date(ordered, _EXPIRY_LABEL, end_of_month=True)
    made, expires = _dates_without_labels(ordered, made, expires)
    name = _find_name(ordered)
    return OcrResult(
        lines=tuple(ordered),
        batch_number=_find_batch(ordered) or _batch_without_label(ordered),
        manufacturing_date=made,
        expiry_date=expires,
        medicine_name=name,
        composition=_find_composition(ordered),
        manufacturer=_find_manufacturer(ordered),
    )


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


def _agreed(reads: list[Field] | list[DateField]) -> Field | DateField | None:
    """Many boxes show a detail twice, in print and on a sticker, and one can be misread."""
    times = Counter(read.value for read in reads)
    return max(reads, key=lambda read: (times[read.value], read.confidence), default=None)


def _find_date(lines: list[TextLine], label: re.Pattern, *, end_of_month: bool) -> DateField | None:
    beside, nearby = [], []
    for text, confidence, line, start in _values_for(lines, label):
        found = parse_date(text, end_of_month=end_of_month)
        if found and start == 0:
            # A row of dates below a row of labels. The expiry date is the later one.
            rest = text[text.find(found[0]) + len(found[0]) :]
            other = parse_date(rest, end_of_month=end_of_month)
            if other and (other[1] > found[1]) is end_of_month:
                found = other
        if found:
            raw, value, month_only = found
            place = start + max(0, text.find(raw))
            area = line.part(place, place + len(raw))
            field = DateField(raw, value, confidence, month_only, area)
            (beside if start else nearby).append(field)
    return _agreed(beside) or next(iter(nearby), None)


def _dates_without_labels(
    lines: list[TextLine], made: DateField | None, expires: DateField | None
) -> tuple[DateField | None, DateField | None]:
    """Two dates without a label: the earlier is manufacture. One alone: expiry."""
    if made and expires:
        return made, expires
    known = {field.raw for field in (made, expires) if field}
    loose: dict[date, TextLine] = {}
    for line in lines:
        if _ANY_LABEL.search(line.text) or _PRICE_OR_LICENCE.search(line.text):
            continue
        found = parse_date(line.text, end_of_month=True)
        # "10.25" could be a price. A whole year or the name of a month is certain.
        if found and found[0] not in known and re.search(r"[A-Za-z]{3}|\d{4}", found[0]):
            loose.setdefault(found[1], line)

    def guess(day: date, *, end_of_month: bool) -> DateField:
        line = loose[day]
        raw, value, month_only = parse_date(line.text, end_of_month=end_of_month)
        start = max(0, line.text.find(raw))
        area = line.part(start, start + len(raw))
        return DateField(raw, value, line.confidence, month_only, area, labelled=False)

    days = sorted(loose)
    if made is None and expires is None:
        if len(days) >= 2:
            made = guess(days[0], end_of_month=False)
        if days:
            expires = guess(days[-1], end_of_month=True)
    elif expires is None and days and days[-1] > made.value:
        expires = guess(days[-1], end_of_month=True)
    elif made is None and days and days[0] < expires.value:
        made = guess(days[0], end_of_month=False)
    return made, expires


_BATCH_TOKEN = re.compile(r"[A-Z0-9][A-Z0-9/\-]{3,19}(?![A-Z0-9])", re.IGNORECASE)
# "LOT:053" is one, but "LOT 100 TABLETS" is not.
_SHORT_BATCH = r"\d{3}(?![A-Z0-9])"
# Some are printed in two parts: "B.No. DF 8262". Only a label makes that certain.
_BATCH_IN_PARTS = r"[A-Z]{1,3} \d{3,8}(?![A-Z0-9])"


def _is_a_whole_date(token: str) -> bool:
    """ "04-2010" below the word LOT is the expiry date of the next row, not the batch."""
    found = parse_date(token, end_of_month=True)
    return bool(found and found[0] == token and re.search(r"(?<!\d)20\d\d(?!\d)", token))


def _find_batch(lines: list[TextLine]) -> Field | None:
    beside, nearby, doubtful = [], [], []
    for text, confidence, line, start in _values_for(lines, _BATCH_LABEL):
        match = re.match(
            rf"[\s.:#\-]*({_BATCH_IN_PARTS}|{_BATCH_TOKEN.pattern}|{_SHORT_BATCH})",
            text,
            re.IGNORECASE,
        )
        # A batch number always has a digit. This skips words such as "BATCH SIZE".
        if (
            match
            and re.search(r"\d", match[1])
            and not _NOT_A_BATCH.fullmatch(match[1])
            and not _PRICE_OR_LICENCE.search(match[1])
            and not _is_a_whole_date(match[1])
            and (len(match[1]) > 3 or not start or re.search(r"[:.#°º]\s*$", line.text[:start]))
        ):
            found = _batch(match[1], confidence, line, start + match.start(1))
            if not start:
                nearby.append(found)
            elif text[0] in "1Il|" and line.text[start - 1].isalpha():
                # "LOT1053" can be "LOT:053", so anything clearer on the package is better.
                doubtful.append(replace(found, labelled=False))
            else:
                beside.append(found)
    return _agreed(beside) or next(iter(nearby + doubtful), None)


def _batch_without_label(lines: list[TextLine]) -> Field | None:
    """A number beside the dates, else a code of capitals and digits.

    Anything that is clearly something else is left out.
    """
    if beside := _number_beside_a_date(lines):
        return beside
    for line in lines:
        if (
            _PRICE_OR_LICENCE.search(line.text)
            or _MADE_LABEL.search(line.text)
            or _EXPIRY_LABEL.search(line.text)
        ):
            continue
        for match in re.finditer(rf"(?<![\w/.\-]){_BATCH_TOKEN.pattern}", line.text):
            token = match.group()
            mixed = re.search(r"[A-Z]", token) and re.search(r"\d", token)
            if (
                mixed
                and token == token.upper()
                and not _NOT_A_BATCH.fullmatch(token)
                and not _BRAND_OR_PLACE.match(line.text, match.start())
                and not parse_date(token, end_of_month=True)
            ):
                found = _batch(token, line.confidence, line, match.start())
                return replace(found, labelled=False)
    return None


def _number_beside_a_date(lines: list[TextLine]) -> Field | None:
    """Some stickers name only the dates: "240460" above "FAB:08.24" and "EXP:08.27"."""
    dates = [o for o in lines if _MADE_LABEL.match(o.text) or _EXPIRY_LABEL.match(o.text)]
    for line in lines:
        if re.fullmatch(r"\d{5,8}[A-Z]?", line.text) and any(
            # The same size of print, one row further. Stickers are often put on sideways.
            dist(line.center, other.center) < 2.2 * other.print_height
            and 0.6 < line.print_height / other.print_height < 1.6
            for other in dates
        ):
            return replace(_batch(line.text, line.confidence, line, 0), labelled=False)
    return None


def _batch(raw: str, confidence: float, line: TextLine, start: int) -> Field:
    raw = raw.rstrip("-/")
    return Field(raw, normalize_batch(raw), confidence, line.part(start, start + len(raw)))


def normalize_batch(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def _find_composition(lines: list[TextLine]) -> Field | None:
    """After "Composition:", else a line that is only a strength, else the first strength."""
    for line in lines:
        if label := _COMPOSITION_LABEL.match(line.text):
            return _field(line.cut(label.end(), len(line.text)))
    for line in lines:
        if _DOSE_LINE.fullmatch(line.text):
            return replace(_field(line), labelled=False)
    for line in lines:
        if token := _DOSE_TOKEN.search(line.text):
            return replace(_field(line.cut(*token.span())), labelled=False)
    return None


_IN_MG = {"mcg": 0.001, "mg": 1, "g": 1000}


def doses(text: str) -> set[str]:
    """{"500mg", "5ml"} from "500 mg / 5 ml", and also from "0.5 g / 5 ml"."""
    text = re.sub(r"\s*\bPER\s?CENT\b", "%", text, flags=re.IGNORECASE)
    # "150/12,5 mg" is 150 mg and 12.5 mg.
    text = re.sub(
        r"(\d)\s*/\s*(?=\d+(?:[.,]\d+)?\s*(MCG|MG|G)\b)", r"\1 \2 / ", text, flags=re.IGNORECASE
    )
    found = set()
    for match in re.finditer(_DOSE, text, re.IGNORECASE):
        number, unit = re.fullmatch(r"([\d.,]+)\s*(\D+)", match.group().lower()).groups()
        amount = float(number.replace(",", "."))
        if unit in _IN_MG:
            amount, unit = amount * _IN_MG[unit], "mg"
        found.add(f"{amount:g}{unit}")
    return found


def _find_manufacturer(lines: list[TextLine]) -> Field | None:
    """The maker if it is named, else who sells it, else a line that reads like a company."""
    sold = None
    for line in lines:
        if label := _MAKER_LABEL.search(line.text):
            rest = line.cut(label.end(), len(line.text))
            if not re.search(r"[A-Za-z]{3}", rest.text):
                below = [o for o in _neighbours(line, lines) if not _ANY_LABEL.match(o.text)]
                if not below:
                    continue
                rest = below[0]
            # The address follows after a comma: "Northfield Labs Pvt, Ltd, Plot 12".
            name = re.split(r",(?!\s*(?:LTD|PVT|PRIVATE|LIMITED|INC)\b)", rest.text, flags=re.I)[0]
            found = _field(rest.cut(0, len(name)) if rest.text else rest)
            if not label["sold"]:
                return found
            sold = sold or replace(found, labelled=False)
    if sold:
        return sold
    for line in lines:
        if _COMPANY.search(line.text) and not _ANY_LABEL.match(line.text):
            return replace(_field(line), labelled=False)
    return None


def _field(line: TextLine) -> Field:
    text = " ".join(line.text.split()).strip(" .:;,-")
    return Field(text, text, line.confidence, line.part(0, len(line.text)))


# --- The name -------------------------------------------------------------------

_NOT_A_NAME = re.compile(
    r"\b(?:STORE|KEEP|REACH|CHILDREN|DOSAGE|WARNING|SCHEDULE|PRESCRIPTION|ORAL USE|RX ONLY|"
    r"MARKETED|(?:MANUFACTURED|MADE|PRODUCED|MFG|MFD)\.? BY|COMPOSITION|WWW|M\.?R\.?P)\b",
    re.IGNORECASE,
)
# Often printed on the same line as the name, but not part of it.
DESCRIPTIONS = re.compile(
    r"\b(?:TABLETS?|TABS?|CAPSULES?|CAPS?|IP|BP|USP|MG|MCG|ML)\b", re.IGNORECASE
)


def name_candidates(lines: tuple[TextLine, ...] | list[TextLine]) -> tuple[TextLine, ...]:
    """The most likely first: an explicit "Medicine:" line, then large print that is mostly letters.

    The medicine name is nearly always the largest print on a package. A strength beside it is
    one more sign.
    """
    named = []
    for line in lines:
        if label := _NAME_LABEL.match(line.text):
            named.append(line.cut(label.end(), len(line.text)))
    possible = [line for line in lines if _could_be_a_name(line.text)]
    largest = max((line.print_height for line in possible), default=1) or 1

    def score(line: TextLine) -> float:
        letters = sum(c.isalpha() for c in line.text) / max(1, len(line.text.replace(" ", "")))
        return (
            0.7 * line.print_height / largest
            + 0.2 * letters
            + 0.1 * bool(_DOSE_TOKEN.search(line.text))
        )

    return (*named, *sorted(possible, key=score, reverse=True))


def _could_be_a_name(text: str) -> bool:
    if _ANY_LABEL.match(text) or _NAME_LABEL.match(text) or _NOT_A_NAME.search(text):
        return False
    if _COMPANY.search(text) or _DOSE_LINE.fullmatch(text):
        return False
    rest = DESCRIPTIONS.sub("", text)
    if found := parse_date(rest, end_of_month=True):
        rest = rest.replace(found[0], "")
    return sum(character.isalpha() for character in rest) >= 3


def plain_name(text: str) -> str:
    """Without the strength and form that follow it: "Demoxil 250 mg Capsules" is "Demoxil"."""
    text = " ".join(text.split())
    return _TRAILING.sub("", text).strip(" .:;,-") or text


def _find_name(lines: list[TextLine]) -> Field | None:
    best = next(iter(name_candidates(lines)), None)
    if best is None:
        return None
    raw = best.text.strip()
    labelled = any(_NAME_LABEL.match(line.text) for line in lines)
    return Field(raw, plain_name(raw), best.confidence, best.part(0, len(best.text)), labelled)
