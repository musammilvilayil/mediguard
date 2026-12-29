"""What a medicine code says, and when two medicines are the same formulation."""

from datetime import date

import pytest
from app.services.codes import check_digit, decode, normal_gtin
from app.services.formulation import formulation_key, split_composition, strength_value

GTIN = "09520000000011"


@pytest.mark.parametrize(
    "content",
    [
        "]d201095200000000111728022910SMP2401A\x1d21DEMO0001",
        "\x1d01095200000000111728022921DEMO0001\x1d10SMP2401A",
        "(01)09520000000011(17)280229(10)SMP2401A(21)DEMO0001",
        "https://id.example.org/01/09520000000011/10/SMP2401A/21/DEMO0001?17=280229",
    ],
)
def test_gs1_codes_say_the_same_in_every_way_of_writing(content):
    found = decode(content)
    assert (found.gtin, found.batch_number, found.serial_number) == (GTIN, "SMP2401A", "DEMO0001")
    assert found.expiry_date == date(2028, 2, 29)


def test_the_labelled_text_of_indian_packages():
    found = decode(
        "1. Unique Product Identification Code: 09520000000011\n"
        "2. Proper and generic name of the drug: Paracetamol Tablets IP 500 mg\n"
        "3. Brand Name: Samplomol 500\n"
        "4. Name and Address of the Manufacturer: SAMPLE Northfield Labs, Plot 4, Baddi\n"
        "5. Batch Number: SMP2401A\n6. Date of Manufacturing: 03/2025\n7. Date of Expiry: 02/2028"
    )
    assert (found.format, found.gtin, found.batch_number) == ("STRUCTURED_TEXT", GTIN, "SMP2401A")
    assert found.generic_name == "Paracetamol Tablets IP 500 mg"
    assert found.manufacturer.startswith("SAMPLE Northfield Labs")
    assert (found.manufacturing_date, found.expiry_date) == (date(2025, 3, 1), date(2028, 2, 29))


@pytest.mark.parametrize("content", ["https://shop.example/offer", "WIFI:S:home;P:secret;;", "x"])
def test_other_codes_are_not_about_a_medicine(content):
    assert not decode(content).about_a_medicine


def test_a_day_of_zero_is_the_end_of_the_month_and_a_wrong_date_is_named():
    assert decode(f"(01){GTIN}(17)280200").expiry_date == date(2028, 2, 29)
    broken = decode(f"(01){GTIN}(17)281399")
    assert broken.expiry_date is None
    assert broken.problems


def test_gtin_check_digit():
    assert check_digit("0952000000001") == "1"
    assert normal_gtin("9520000000011") == GTIN  # 13 digits
    assert normal_gtin("09520000000012") is None
    assert decode("(01)09520000000012(10)A1").problems


# --- Formulation -------------------------------------------------------------------


def test_equal_strengths_are_equal_however_they_are_written():
    assert strength_value("0.5 g") == strength_value("500 mg") == strength_value("500mg")
    assert strength_value("120 mg/5 ml") == strength_value("24 mg/ml")
    assert strength_value("500 mg") != strength_value("650 mg")
    assert strength_value("one tablet") is None


def test_the_same_formulation_needs_every_part_to_be_equal():
    parts = [("Paracetamol", "500 mg")]
    key = formulation_key(parts, "Tablet", "Oral", "Conventional")
    assert key == formulation_key([("acetaminophen", "0.5 g")], "tablets", "oral", "conventional")
    others = [
        ([("Paracetamol", "650 mg")], "Tablet", "Oral", "Conventional"),
        ([*parts, ("Caffeine", "65 mg")], "Tablet", "Oral", "Conventional"),
        (parts, "Capsule", "Oral", "Conventional"),
        (parts, "Tablet", "Rectal", "Conventional"),
        (parts, "Tablet", "Oral", "Extended release"),
    ]
    assert key not in [formulation_key(*other) for other in others]


def test_without_every_part_there_is_no_formulation():
    assert formulation_key([("Paracetamol", None)], "Tablet", "Oral", "Conventional") is None
    assert formulation_key([("Paracetamol", "500 mg")], "Tablet", "Oral", None) is None
    assert formulation_key([], "Tablet", "Oral", "Conventional") is None


def test_strengths_are_only_shared_out_when_it_is_clear_to_whom():
    assert split_composition("Irbesartan and amlodipine", "150 mg / 5 mg") == [
        ("Irbesartan", "150 mg"),
        ("amlodipine", "5 mg"),
    ]
    assert split_composition("A + B", "150 mg") == [("A", None), ("B", None)]
