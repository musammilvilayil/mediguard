from datetime import date

import pytest
from app.config import Settings
from app.database.connection import get_engine
from app.database.seed import seed_photo_tests, seed_reference_data
from app.services.matching import Match, match_package, normalize_name
from app.services.ocr import TextLine, parse_fields
from sqlalchemy.orm import Session

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)


@pytest.fixture
def db():
    with Session(get_engine()) as session:
        seed_reference_data(session)
        yield session


def read(*texts, confidence=0.95):
    """Lines of print from top to bottom, the first one largest."""
    return parse_fields(
        [
            TextLine(text, confidence, 0, i * 100, 10 * len(text), i * 100 + (60 if i == 0 else 20))
            for i, text in enumerate(texts)
        ]
    )


def statuses(db, *texts, **options):
    result = match_package(db, read(*texts, **options), SETTINGS)
    return result, [field.status.value for field in result.fields]


def test_consistent_package(db):
    result, found = statuses(db, "Samplomol 500", "B.No. SMP2401A", "MFG 03/2025 EXP 02/2028")
    assert found == ["exact"] * 4
    assert result.batch.batch_number == "SMP2401A"
    assert result.conflicts == ()


@pytest.mark.parametrize("name", ["SAMPLOMOL 500", "Samplomol®500mg", "Samplomol 500 Tablets IP"])
def test_harmless_differences_in_the_name_are_exact(db, name):
    result, found = statuses(db, name, "B.No. smp-2401a")
    assert found[:2] == ["exact", "exact"]
    assert result.medicine.medicine_name == "Samplomol 500"


def test_strength_printed_on_another_line(db):
    result, _ = statuses(db, "Samplomol", "500 mg paracetamol", "B.No. SMP2401A")
    assert result.medicine.medicine_name == "Samplomol 500"


def test_different_strength_is_a_different_medicine(db):
    """The batch belongs to Samplomol 500, but the box says 650."""
    result, found = statuses(db, "Samplomol 650", "B.No. SMP2401A")
    assert found[:2] == ["exact", "conflicting"]
    assert "Samplomol 500" in result.conflicts[0].note
    assert result.batch is None


def test_misspelled_brand_is_partial(db):
    _, found = statuses(db, "Samplomoll 500", "B.No. SMP2401A")
    assert found[0] == "partial"


@pytest.mark.parametrize("name", ["Samplomoll 500 Tablets IP", "Samplomo1 500mg"])
def test_misspelled_brand_with_other_words_is_still_partial(db, name):
    result, found = statuses(db, name, "B.No. SMP2401A")
    assert found[0] == "partial"
    assert result.medicine.medicine_name == "Samplomol 500"


def test_a_misread_letter_is_not_called_a_misspelling_when_the_strength_is_apart(db):
    """The strength stands on its own line, and a small l was read as a capital I."""
    result, found = statuses(db, "ExampIostatin", "10 mg", "B.No. EXS1003")
    assert found[0] == "partial"
    assert "misspelling" not in result.fields[0].note
    seed_photo_tests(db)
    real, _ = statuses(db, "Oxycodon-HCI Winthrop", "10 mg Retardtabletten", "Ch.-B.: 6230058")
    assert real.batch.reference_code == "SAMPLE-PHOTO-0003-WRONG-DATE"
    assert "misspelling" not in real.fields[0].note
    wrong, _ = statuses(db, "Exampkostatin", "10 mg", "B.No. EXS1003")
    assert "misspelling" in wrong.fields[0].note


@pytest.mark.parametrize(("batch", "name"), [("SMP2401A", "500"), ("SML6501", "650")])
def test_brand_without_its_strength_is_partial_and_follows_the_batch(db, batch, name):
    result, found = statuses(db, "Samplomol", f"B.No. {batch}")
    assert found[:2] == ["partial", "exact"]
    assert result.medicine.medicine_name == f"Samplomol {name}"


def test_other_numbers_on_the_package_are_not_a_strength(db):
    """Without a unit, 500 here is a pack size, not the strength."""
    _, found = statuses(db, "Samplomol", "Pack of 500", "B.No. SMP2401A")
    assert found[0] == "partial"


def test_unrecorded_strength_is_not_matched_to_a_similar_one(db):
    _, found = statuses(db, "Samplomol 250", "B.No. SMP2401A")
    assert found[0] == "unavailable"


def test_unknown_medicine_is_unavailable_even_if_its_batch_number_exists(db):
    """Batch numbers are unique per medicine only, so this is not a conflict."""
    result, found = statuses(db, "Somethingelse 20", "B.No. SMP2401A")
    assert found[:2] == ["unavailable", "unavailable"]
    assert result.name_read == "Somethingelse 20"


def test_unknown_batch_is_unavailable_and_says_why(db):
    result, found = statuses(db, "Samplomol 500", "B.No. ZZZ9999", "EXP 02/2028")
    assert found == ["exact", "unavailable", "unavailable", "unavailable"]
    assert "may be incomplete" in result.fields[1].note


def test_batch_with_lookalike_characters_is_partial(db):
    _, found = statuses(db, "Samplomol 500", "B.No. 5MP24O1A")
    assert found[1] == "partial"


def test_different_dates_conflict(db):
    result, found = statuses(db, "Samplomol 500", "B.No. SMP2401A", "MFG 03/2025 EXP 02/2029")
    assert found == ["exact", "exact", "exact", "conflicting"]
    assert result.fields[3].reference == "2028-02-29"


@pytest.mark.parametrize(
    ("printed", "status"),
    [("1/26", "partial"), ("11/26", "exact"), ("01/26", "conflicting"), ("1/27", "conflicting")],
)
def test_a_month_that_may_miss_a_digit_is_no_conflict(db, printed, status):
    """Read on a real box of Levorec 500 that says 11/26."""
    seed_photo_tests(db)
    _, found = statuses(db, "Levorec 750", "Lot: 003", f"Per:{printed}")
    assert found[3] == status


def test_full_dates_are_compared_to_the_day(db):
    _, right = statuses(db, "Mockazole 20", "B.No. MKZ1102", "EXP 14/01/2028")
    _, wrong = statuses(db, "Mockazole 20", "B.No. MKZ1102", "EXP 15/01/2028")
    assert (right[3], wrong[3]) == ("exact", "conflicting")


def test_missing_record_dates_are_unavailable(db):
    _, found = statuses(db, "Samplosone Cream", "B.No. SCR0099", "MFG 01/2025 EXP 01/2027")
    assert found == ["exact", "exact", "unavailable", "unavailable"]


def test_uncertain_reading_is_never_a_conflict(db):
    _, found = statuses(db, "Samplomol 650", "B.No. SMP2401A", "EXP 02/2029", confidence=0.5)
    assert Match.CONFLICTING not in found
    assert found == ["unavailable"] * 4


def test_nothing_read(db):
    result, found = statuses(db)
    assert found == ["unavailable"] * 4
    assert result.batch is result.medicine is result.name_read is None


def test_name_normalisation():
    assert normalize_name("  Demoxil®250MG ") == "demoxil 250 mg"
    assert normalize_name("Crème 0.5%") == "creme 0.5"


def test_a_decimal_comma_in_the_strength(db):
    seed_photo_tests(db)
    result, _ = statuses(db, "SAMPLEX", "COARAVEN 150/12,5 mg", "LOT:P093", "EXP:11/2026")
    assert result.medicine.medicine_name == "Coaraven 150/12.5"
    assert result.status("composition") is Match.EXACT


@pytest.mark.parametrize(
    ("maker", "status"),
    [("Laboratoires GALPHARMA", "exact"), ("Pharma", "unavailable"), ("Hikma Pharma", "partial")],
)
def test_general_words_in_a_company_name_are_not_compared(db, maker, status):
    seed_photo_tests(db)
    result, _ = statuses(db, "Clamycine 250", "LOT: G253", maker)
    assert result.status("manufacturer").value == status


def test_a_misspelled_brand_whose_strength_is_printed_elsewhere(db):
    """The brand appears twice, and the clearest print decides how certain it is."""
    seed_photo_tests(db)
    ocr = parse_fields(
        [
            TextLine("ESTRADO", 1.0, 0, 0, 400, 60),
            TextLine("Lot :4007", 0.99, 0, 200, 90, 220),
            TextLine("ESTRADO 2mg", 0.96, 0, 300, 110, 320),
        ]
    )
    result = match_package(db, ocr, SETTINGS)
    assert result.misspelling_of == "Estrada 2"
    assert result.status("medicine_name") is Match.CONFLICTING


def test_month_only_expiry_matches_any_day_of_that_month(db):
    result, found = statuses(db, "Mockazole 20", "B.No. MKZ1102", "EXP 01/2028")
    assert found[3] == "exact"
    assert result.batch.expiry_date == date(2028, 1, 14)
