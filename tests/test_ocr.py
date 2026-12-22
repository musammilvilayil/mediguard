"""Field parsing, with a fake engine. No model is loaded."""

from datetime import date

import numpy as np
import pytest
from app.config import Settings
from app.services import ocr
from app.services.ocr import TextLine, parse_date, parse_fields

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)


def line(text, row=0, left=0.0, confidence=0.95, height=20) -> TextLine:
    return TextLine(text, confidence, left, row * 30.0, left + 10 * len(text), row * 30.0 + height)


@pytest.mark.parametrize(
    ("text", "expected", "month_only"),
    [
        ("02/2028", date(2028, 2, 29), True),
        ("02/28", date(2028, 2, 29), True),
        ("02-2027", date(2027, 2, 28), True),
        ("2028-02", date(2028, 2, 29), True),
        ("FEB 2028", date(2028, 2, 29), True),
        ("Feb.28", date(2028, 2, 29), True),
        ("FEBRUARY 2028", date(2028, 2, 29), True),
        ("FEB2028", date(2028, 2, 29), True),
        ("14/01/2028", date(2028, 1, 14), False),
        ("14.01.28", date(2028, 1, 14), False),
        ("14 JAN 2028", date(2028, 1, 14), False),
        ("2028-01-14", date(2028, 1, 14), False),
        ("O2/2O28", date(2028, 2, 29), True),
        ("12/2O28", date(2028, 12, 31), True),
    ],
)
def test_dates_are_understood_in_the_usual_formats(text, expected, month_only):
    _, value, only_month = parse_date(text, end_of_month=True)
    assert (value, only_month) == (expected, month_only)


def test_month_only_manufacture_date_means_the_first_day():
    assert parse_date("03/2025", end_of_month=False)[1] == date(2025, 3, 1)


@pytest.mark.parametrize("text", ["13/2028", "31/02/2028", "00/2028", "hello", "", "1234567", "99"])
def test_impossible_dates_are_not_guessed(text):
    assert parse_date(text, end_of_month=True) is None


@pytest.mark.parametrize(
    ("text", "batch"),
    [
        ("BATCH SMP2401A", "SMP2401A"),
        ("Batch No. SMP2401A", "SMP2401A"),
        ("B.No.: SMP-2401A", "SMP2401A"),
        ("B. NO SMP2401A", "SMP2401A"),
        ("LOT: 12345", "12345"),
        ("Lot No:AB/123", "AB123"),
        ("LOTTO 22B01", "22B01"),
    ],
)
def test_batch_labels(text, batch):
    assert parse_fields([line(text)]).batch_number.value == batch


@pytest.mark.parametrize(
    "text", ["BATCH SIZE LARGE", "A LOT OF CARE", "Samplomol 500", "SUBNET 10", "BATCH"]
)
def test_words_that_are_not_batch_numbers_are_ignored(text):
    assert parse_fields([line(text)]).batch_number is None


def test_everything_on_one_line():
    result = parse_fields([line("B.No.SMP2401A MFG.03/2025 EXP.02/2028")])
    assert result.batch_number.raw == "SMP2401A"
    assert result.manufacturing_date.value == date(2025, 3, 1)
    assert result.expiry_date.value == date(2028, 2, 29)


def test_values_to_the_right_of_their_labels():
    result = parse_fields(
        [
            line("BATCH NO.", 0),
            line("SMP2401A", 0, left=130),
            line("MFG DATE", 1),
            line("03/2025", 1, left=130),
            line("EXP DATE", 2),
            line("02/2028", 2, left=130),
        ]
    )
    assert result.batch_number.value == "SMP2401A"
    assert result.manufacturing_date.value == date(2025, 3, 1)
    assert result.expiry_date.value == date(2028, 2, 29)


def test_value_below_its_label():
    result = parse_fields([line("EXPIRY", 0), line("02/2028", 1)])
    assert result.expiry_date.value == date(2028, 2, 29)


def test_an_unlabelled_date_is_a_guess_at_the_expiry_date():
    """The addendum (X3) asks for this. Before it, dates without a label were not used."""
    result = parse_fields([line("Samplomol", 0), line("02/2028", 5)])
    assert result.expiry_date.value == date(2028, 2, 29)
    assert result.expiry_date.labelled is False
    assert result.manufacturing_date is None


def test_one_date_is_never_used_for_both_fields():
    result = parse_fields([line("MFG", 0), line("EXP 02/2028", 1)])
    assert result.manufacturing_date is None
    assert result.expiry_date.value == date(2028, 2, 29)


def test_confidence_is_the_lower_of_label_and_value():
    result = parse_fields([line("EXP", 0, confidence=0.9), line("02/2028", 0, 50, confidence=0.6)])
    assert result.expiry_date.confidence == 0.6


def test_the_largest_print_comes_first_among_possible_names():
    lines = [
        line("Paracetamol Tablets IP", 1, height=24),
        line("Samplomol 500", 0, height=40),
        line("EXP 02/2028", 3, height=60),
        line("Keep away from children", 4),
    ]
    names = [candidate.text for candidate in parse_fields(lines).name_candidates]
    assert names == ["Samplomol 500", "Paracetamol Tablets IP"]


def test_engine_is_chosen_by_the_settings(monkeypatch):
    monkeypatch.setitem(ocr.ENGINES, "easyocr", lambda _pixels: [line("LOT A1234")])
    settings = Settings(_env_file=None, jwt_secret="x" * 32, ocr_engine="easyocr")
    result = ocr.read_package(np.zeros((10, 10, 3), np.uint8), settings)
    assert result.batch_number.value == "A1234"
    assert result.to_dict()["lines"] == [{"text": "LOT A1234", "confidence": 0.95}]


def test_rapidocr_output_is_converted(monkeypatch):
    """Calls the real adapter, which conftest replaces for every other test."""

    class Output:
        boxes = np.array([[[1, 2], [50, 2], [50, 20], [1, 20]]])
        txts = ("LOT A1234",)
        scores = (0.9,)

    monkeypatch.setattr(ocr, "_rapidocr", lambda: lambda _pixels: Output)
    (read,) = ocr._read_with_rapidocr(np.zeros((30, 60, 3), np.uint8))
    assert (read.text, read.left, read.bottom) == ("LOT A1234", 1.0, 20.0)


def test_no_text_gives_empty_fields(monkeypatch):
    class Output:
        boxes = txts = scores = None

    monkeypatch.setattr(ocr, "_rapidocr", lambda: lambda _pixels: Output)
    result = ocr.read_package(np.zeros((30, 60, 3), np.uint8), SETTINGS)
    assert result.lines == ()
    assert result.batch_number is result.expiry_date is result.manufacturing_date is None


# --- Where each detail is in the photo ------------------------------------------------


def test_a_detail_is_located_inside_its_line():
    line = TextLine("EXP 02/2028", 0.9, 100, 10, 210, 30)
    area = ocr.parse_fields([line]).expiry_date.area
    assert area[0] == pytest.approx((141, 10), abs=2)  # after "EXP "
    assert area[1:3] == ((210, 10), (210, 30))


def test_a_tilted_line_gives_a_tilted_area():
    corners = ((0, 100), (100, 0), (110, 10), (10, 110))
    line = TextLine("LOT AB1234", 0.9, 0, 0, 110, 110, corners)
    area = ocr.parse_fields([line]).batch_number.area
    assert area[0] == pytest.approx((41, 59), abs=1)
    assert area[0][0] + area[0][1] == pytest.approx(100)  # still on the tilted edge
    assert area[1] == (100, 0)


def test_positions_from_an_enlarged_cut_out_fit_the_whole_photo(monkeypatch):
    line = TextLine("LOT AB1234", 0.9, 0, 0, 200, 40, ((0, 0), (200, 0), (200, 40), (0, 40)))
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", lambda _pixels: [line])
    settings = Settings(_env_file=None, jwt_secret="x" * 32)
    found = ocr.read_package(np.zeros((9, 9, 3)), settings, origin=(50, 60), scale=2)
    assert found.lines[0].corners[2] == (150, 80)
    assert found.batch_number.area[0] == pytest.approx((91, 60), abs=1)


def test_print_on_its_side_is_located_in_the_upright_photo(monkeypatch):
    """The photo is 1600 wide and 800 high, so the small copy is half as large, then turned."""
    seen = []

    def engine(pixels):
        seen.append(pixels.shape[:2])
        corners = ((100, 40), (300, 40), (300, 60), (100, 60))
        return [TextLine("LOT AB1234", 0.9, 100, 40, 300, 60, corners)]

    monkeypatch.setitem(ocr.ENGINES, "rapidocr", engine)
    settings = Settings(_env_file=None, jwt_secret="x" * 32)
    found = ocr.read_stamp(np.zeros((800, 1600, 3), np.uint8), settings, turned=True)
    assert seen == [(800, 400)]
    line = found.lines[0]
    assert line.corners == ((80, 600), (80, 200), (120, 200), (120, 600))
    assert (line.left, line.top, line.right, line.bottom) == (80, 200, 120, 600)
    # "AB1234" is the upper part of the line, because the print runs upwards.
    xs, ys = zip(*found.batch_number.area, strict=True)
    assert (min(xs), max(xs), min(ys)) == (80, 120, 200)
    assert max(ys) < 450

    level = ocr.read_stamp(np.zeros((800, 1600, 3), np.uint8), settings, turned=False)
    assert level.lines[0].corners[0] == (200, 80)
