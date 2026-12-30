"""The reading rules of the addendum (X3), each with made-up lines of text."""

from datetime import date

import pytest
from app.services import ocr
from app.services.parsing import TextLine, doses, parse_date, parse_fields, plain_name


def line(text, row=0, left=0.0, confidence=0.95, height=20) -> TextLine:
    return TextLine(text, confidence, left, row * 40.0, left + 10 * len(text), row * 40.0 + height)


def read(*texts: str):
    """One line below the other, the first one printed larger."""
    return parse_fields([line(t, i, height=36 if i == 0 else 20) for i, t in enumerate(texts)])


# --- Batch number ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "batch"),
    [
        ("Batch: AB12", "AB12"),
        ("LOT NO. 22B01-7", "22B017"),
        ("b.no A1B2C3D4E5F6G7H8I9J0", "A1B2C3D4E5F6G7H8I9J0"),  # 20 characters
        ("BATCH NO: 500MG LOT TX4410", "TX4410"),
    ],
)
def test_labelled_batch_numbers(text, batch):
    found = read("Samplomol", text).batch_number
    assert (found.value, found.labelled) == (batch, True)


@pytest.mark.parametrize("text", ["BATCH A12", "BATCH 500MG", "LOT 10TABLETS", "BATCH SIZE"])
def test_too_short_tokens_and_strengths_are_not_batch_numbers(text):
    assert read("Samplomol", text).batch_number is None


def test_a_code_without_a_label_is_a_guess():
    found = read("Samplomol 500", "SMP2401A").batch_number
    assert (found.value, found.labelled) == ("SMP2401A", False)


@pytest.mark.parametrize(
    "text",
    ["500MG", "10X15", "Samplomol500", "JAN2028", "MRP RS99X", "Lic No KTK25B", "31/JAN/2028"],
)
def test_other_codes_are_not_taken_for_a_batch_number(text):
    assert read("Samplomol", text).batch_number is None


# The next four come from photos of real packages, see datasets/medicine_images/real.


@pytest.mark.parametrize(
    ("text", "batch"),
    [
        ("B.No.DF 8262 MPD:JUL.08", "DF8262"),  # in two parts, MFD read as MPD
        ("B.MO.SHY 0180", "SHY0180"),
        ("B.NO.TI-490009", "TI490009"),
        ("Ch.-B.: 6230058", "6230058"),
        ("Ch.B. 77A01", "77A01"),
        ("Chargen-Nr. 77A01", "77A01"),
        ("LOT:053", "053"),  # the next five are on French boxes, see tests/real_photos
        ("Lot: 003", "003"),
        ("LOT N°25004", "25004"),
        ("Lot No25001", "25001"),
        ("Lot N: 1P0981B", "1P0981B"),
        ("Lot N0123", "N0123"),  # here the N belongs to the number
    ],
)
def test_batch_numbers_as_printed_on_real_packages(text, batch):
    found = read("Samplomol", text).batch_number
    assert (found.value, found.labelled) == (batch, True)


@pytest.mark.parametrize(
    "text",
    ["LOT RS 1250", "LOT JUN 2021", "LOT 04-2010", "BATCH SIZE 1000", "Free of charge 77A01"],
)
def test_prices_dates_and_sizes_are_not_batch_numbers(text):
    found = read("Samplomol", text).batch_number
    assert found is None or not found.labelled


@pytest.mark.parametrize("text", ["LOT 100 TABLETS", "Boite BTE/40", "BT/30", "MEFOR850mg"])
def test_box_sizes_and_brands_on_french_boxes_are_not_batch_numbers(text):
    assert read("Samplomol", text).batch_number is None


def test_the_batch_number_that_is_printed_clearly_wins():
    found = read("Samplomol", "LOT1053", "MFG:09/24", "EXP:09/26", "Lot: 053").batch_number
    assert (found.value, found.labelled) == ("053", True)
    # Alone it is a guess, because the 1 can be a colon.
    assert not read("Samplomol", "LOT1053").batch_number.labelled


def test_a_detail_that_is_shown_twice_is_read_once_correctly():
    found = read("Samplomol", "EXP: 11/25", "Per: 11/26", "EXP: 11/26")
    assert found.expiry_date.value == date(2026, 11, 30)


def test_a_number_above_the_dates_is_a_guess():
    sticker = [
        line("Samplomol", height=60),
        TextLine("240460", 1.0, 0, 100, 60, 120),
        TextLine("FAB:08.24", 1.0, 0, 122, 80, 142),
        TextLine("EXP:08.27", 1.0, 0, 144, 80, 164),
        TextLine("9353041", 1.0, 400, 500, 470, 520),
    ]
    found = parse_fields(sticker).batch_number
    assert (found.value, found.labelled) == ("240460", False)
    assert parse_fields([sticker[0], *sticker[2:]]).batch_number is None


def test_the_date_in_the_row_below_is_not_the_batch_number():
    lines = [line("DEPON", 0, height=36), line("LOT", 1), line("04-2010", 1.5, left=20)]
    assert parse_fields(lines).batch_number is None


@pytest.mark.parametrize("text", ["WELSET-650", "DOLO650", "D-89150 Laichingen"])
def test_brands_with_a_strength_and_postcodes_are_not_guessed_as_batch(text):
    assert read("Samplomol", text).batch_number is None


# --- Dates ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2028-02-25", date(2028, 2, 25)),
        ("25/02/2028", date(2028, 2, 25)),
        ("02/25/2028", date(2028, 2, 25)),  # no month 25, so it is swapped
        ("FEB 2028", date(2028, 2, 29)),
        ("25 FEB 2028", date(2028, 2, 25)),
        ("02/2028", date(2028, 2, 29)),
        ("Déc 2027", date(2027, 12, 31)),
        ("FÉVRIER 2027", date(2027, 2, 28)),
        ("JUIL. 2027", date(2027, 7, 31)),
        ("Juin 2027", date(2027, 6, 30)),
        ("Août 2027", date(2027, 8, 31)),
    ],
)
def test_date_styles(text, expected):
    assert parse_date(text, end_of_month=True)[1] == expected


@pytest.mark.parametrize("text", ["MARKETED 20", "JANUMET 50", "DECOLD 10", "25/13/2028"])
def test_words_and_impossible_dates_are_not_dates(text):
    assert parse_date(text, end_of_month=True) is None


@pytest.mark.parametrize("label", ["MFG", "MFD", "Manufactured"])
def test_manufacturing_labels(label):
    assert read("X", f"{label} 03/2025").manufacturing_date.value == date(2025, 3, 1)


@pytest.mark.parametrize("label", ["EXP", "Expiry", "Best Before", "USE BY", "Expiry Date:"])
def test_expiry_labels(label):
    found = read("X", f"{label} 02/2028").expiry_date
    assert (found.value, found.labelled) == (date(2028, 2, 29), True)


def test_labels_on_real_packages():
    german = read("X", "Verw. bis 02/2020").expiry_date
    assert (german.value, german.labelled) == (date(2020, 2, 29), True)
    assert read("X", "verwendbar bis: 02/2020").expiry_date.value == date(2020, 2, 29)
    strip = read("X", "B.No.DF 8262 MPD:JUL.08", "EXP.JUN.11 M.R.P.")
    assert strip.manufacturing_date.value == date(2008, 7, 1)
    assert strip.expiry_date.value == date(2011, 6, 30)


@pytest.mark.parametrize(
    "texts",
    [
        ("Fab:08/24", "Per:08/27"),
        ("FAB: 08/2024", "U.AV:08/2027"),
        ("D.PROD:08.24", "D.EXP:08.27"),
        ("Date Fab: 08/24", "A UuLav: 08/27"),  # "A Util. av:" as it was read
        ("Man. Date 08/2024", "Péremption 08/2027"),
    ],
)
def test_labels_on_french_boxes(texts):
    found = read("X", *texts)
    assert (found.manufacturing_date.value, found.manufacturing_date.labelled) == (
        date(2024, 8, 1),
        True,
    )
    assert (found.expiry_date.value, found.expiry_date.labelled) == (date(2027, 8, 31), True)


@pytest.mark.parametrize(
    "text", ["Fabriqué par Samplab 08/2027", "Take 2 per day 08/2027", "Perilium 08/2027"]
)
def test_french_words_that_look_like_labels_are_none(text):
    found = read("X", text)
    dates = [found.manufacturing_date, found.expiry_date]
    assert not any(field.labelled for field in dates if field)


def test_two_dates_without_labels_are_made_and_expires_in_any_order():
    found = read("Samplomol", "02/2028", "03/2025")
    assert found.manufacturing_date.value == date(2025, 3, 1)
    assert found.expiry_date.value == date(2028, 2, 29)
    assert not found.manufacturing_date.labelled
    assert not found.expiry_date.labelled


def test_one_label_explains_the_other_date():
    found = read("Samplomol", "MFG 03/2025", "02/2028")
    assert found.expiry_date.value == date(2028, 2, 29)
    earlier = read("Samplomol", "EXP 02/2028", "03/2025")
    assert earlier.manufacturing_date.value == date(2025, 3, 1)


def test_a_row_of_labels_above_a_row_of_dates():
    found = read("Samplomol", "MFG DATE   EXP DATE", "03/2025   02/2028")
    assert found.expiry_date.value == date(2028, 2, 29)
    # Which one belongs to MFG is only known from the order, so it is a guess.
    assert found.manufacturing_date is None or not found.manufacturing_date.labelled


def test_a_price_is_not_a_date():
    found = read("Samplomol", "M.R.P. Rs 10.25", "12.28")
    assert found.expiry_date is None


# --- Composition ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (("Samplomol", "Composition: Paracetamol 500 mg"), "Paracetamol 500 mg"),
        (("Samplomol", "Composition/Strength: 500 mg"), "500 mg"),
        (("Samplomol 650mg", "500mg Capsules"), "500mg Capsules"),  # a line of its own wins
        (("Specimol 120 mg/5 ml Syrup",), "120 mg/5 ml"),
        (("Samplosone 1% cream",), "1%"),
        (("Demohaler 100 mcg",), "100 mcg"),
        (("Samplomol",), None),
    ],
)
def test_composition(texts, expected):
    found = read(*texts).composition
    assert (found.value if found else None) == expected


def test_two_strengths_with_one_unit_and_a_decimal_comma():
    assert doses("150/12,5 mg") == doses("150 mg / 12.5 mg") == {"150mg", "12.5mg"}
    assert doses("120 mg/5 ml") == {"120mg", "5ml"}


def test_doses_are_compared_without_spaces():
    assert doses("500 MG / 5ml") == {"500mg", "5ml"}


# --- Name -------------------------------------------------------------------------


def test_an_explicit_name_wins_over_large_print():
    found = parse_fields([line("HUGE PRINT", 0, height=90), line("Medicine: Samplomol 500", 3)])
    assert found.medicine_name.value == "Samplomol 500"
    assert found.medicine_name.labelled


def test_the_name_is_the_largest_print_without_strength_and_form():
    found = read("Demoxil 250 mg Capsules IP", "Amoxicillin")
    assert found.medicine_name.value == "Demoxil"
    assert found.medicine_name.raw == "Demoxil 250 mg Capsules IP"


def test_a_long_slanted_line_is_not_large_print():
    """Its box is tall, but its letters are small."""
    slanted = TextLine(
        "Store in a dark cupboard", 0.95, 0, 0, 300, 200,
        corners=((0, 180), (290, 0), (300, 18), (10, 200)),
    )  # fmt: skip
    assert parse_fields([slanted, line("Samplomol", 9, height=40)]).medicine_name.value == (
        "Samplomol"
    )


@pytest.mark.parametrize(
    "text",
    [
        "500mg Capsules", "JAN 2028", "FOR ORAL USE", "KEEP OUT OF REACH OF CHILDREN",
        "STORE BELOW 25 C", "BATCH SMP2401A", "EXP 02/2028", "RX ONLY", "Northfield Labs Pvt Ltd",
        "Mfg by Northfield",
    ],
)  # fmt: skip
def test_other_print_is_never_the_name(text):
    lines = [line(text, 0, height=90), line("Samplomol", 3)]
    assert parse_fields(lines).medicine_name.value == "Samplomol"
    assert parse_fields([line(text)]).medicine_name is None


def test_a_name_that_is_only_a_form_is_kept():
    assert plain_name("Tablets") == "Tablets"
    assert plain_name("Samplomol 500") == "Samplomol 500"


# --- Manufacturer ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texts", "maker", "labelled"),
    [
        (("X", "Mfg by: Northfield Labs, Plot 12, Sampletown"), "Northfield Labs", True),
        (("X", "Manufactured by Northfield Pvt, Ltd"), "Northfield Pvt, Ltd", True),
        (("X", "MANUFACTURED BY", "Northfield"), "Northfield", True),
        (("X", "Company: Northfield"), "Northfield", True),
        (("X", "Marketed by Riverbend"), "Riverbend", False),
        (("X", "Marketed by Riverbend", "Mfd. by Northfield"), "Northfield", True),
        (("X", "Riverbend Healthcare"), "Riverbend Healthcare", False),
        (("X", "Mitvertrieb: Riverbend"), "Riverbend", False),
    ],
)
def test_manufacturer(texts, maker, labelled):
    found = read(*texts).manufacturer
    assert (found.value, found.labelled) == (maker, labelled)


def test_a_manufacturing_date_is_not_a_manufacturer():
    assert read("Samplomol", "MFG 03/2025", "Manufactured 03/2025").manufacturer is None


# --- The reader itself ---------------------------------------------------------------


def test_mean_confidence():
    found = parse_fields([line("A", confidence=0.9), line("B", 1, confidence=0.7)])
    assert found.mean_confidence == pytest.approx(0.8)
    assert found.to_dict()["mean_confidence"] == 0.8
    assert parse_fields([]).mean_confidence is None


def test_a_missing_text_reader_is_said_and_does_not_crash(monkeypatch):
    import numpy as np
    from app.config import Settings

    def missing(_pixels):
        raise ImportError("No module named rapidocr")

    monkeypatch.setitem(ocr.ENGINES, "rapidocr", missing)
    settings = Settings(_env_file=None, jwt_secret="x" * 32)
    result = ocr.read_photo(np.zeros((700, 700, 3), np.uint8), settings)
    assert (result.available, result.lines) == (False, ())


def test_small_photos_are_enlarged_and_positions_still_fit(monkeypatch):
    import numpy as np
    from app.config import Settings

    seen = []

    def reader(pixels):
        seen.append(pixels.shape)
        return [TextLine("LOT AB1234", 0.9, 0, 0, 400, 40)]

    monkeypatch.setitem(ocr.ENGINES, "rapidocr", reader)
    settings = Settings(_env_file=None, jwt_secret="x" * 32)
    result = ocr.read_photo(np.zeros((300, 400, 3), np.uint8), settings)
    assert seen == [(900, 1200, 3)]
    assert result.lines[0].right == pytest.approx(400 / 3)
