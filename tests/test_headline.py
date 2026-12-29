"""The first line of a result, and the active ingredients read from the package."""

import fakes
import pytest
from app.config import Settings
from app.database.connection import get_engine
from app.database.seed import seed
from app.services.headline import FIXED, headline
from app.services.ingredients import about_ingredients, printed_ingredients
from app.services.parsing import parse_fields
from sqlalchemy.orm import Session

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)


@pytest.fixture
def db():
    seed(get_engine())
    with Session(get_engine()) as session:
        yield session


def analysis(reason, *, issues=(), ingredients=(), expired=False, **fields):
    """fields: name=(status, readable)"""
    return {
        "reason": reason,
        "expired": expired,
        "ingredients": list(ingredients),
        "quality": {"issues": [{"code": code} for code in issues]},
        "fields": [
            {"field": name, "status": status, "readable": readable}
            for name, (status, readable) in fields.items()
        ],
        "other_fields": [],
    }


NAME, NO_NAME = ("exact", True), ("unavailable", False)
BATCH, UNKNOWN, NO_BATCH = ("exact", True), ("unavailable", True), ("unavailable", False)


@pytest.mark.parametrize(
    ("stored", "words"),
    [
        (analysis("record_match", medicine_name=NAME), "agrees with the record"),
        (analysis("record_match", medicine_name=NAME, expired=True), "has expired"),
        (
            analysis("record_conflict", medicine_name=NAME, expiry_date=("conflicting", True)),
            "The expiry date does not agree",
        ),
        (
            analysis(
                "record_conflict",
                medicine_name=("conflicting", True),
                batch_number=("conflicting", True),
            ),
            "The medicine name and the batch number do not agree",
        ),
        (analysis("not_confirmed", medicine_name=NAME, batch_number=UNKNOWN), "this batch is not"),
        (
            analysis("not_confirmed", medicine_name=NAME, batch_number=BATCH),
            "the expiry date could not be read",
        ),
        (analysis("not_confirmed", medicine_name=UNKNOWN), "This product is not in the records"),
        (
            analysis("not_confirmed", medicine_name=UNKNOWN, ingredients=["Paracetamol"]),
            "The medicine was recognised",
        ),
        (
            analysis("evidence_missing", medicine_name=NAME, batch_number=NO_BATCH),
            "No batch number was found on this side",
        ),
        (
            analysis("evidence_missing", medicine_name=NO_NAME, batch_number=UNKNOWN),
            "The medicine name could not be read",
        ),
        (
            analysis("evidence_missing", issues=["blurry"], medicine_name=NAME),
            "too blurry to read",
        ),
        (analysis("evidence_missing"), "No medicine details were found"),
        *((analysis(reason), title) for reason, (title, _) in FIXED.items()),
    ],
)
def test_every_result_says_what_was_found_and_what_to_do(stored, words):
    found = headline(stored)
    assert words in found["title"]
    assert found["next_step"].endswith(".")
    assert "counterfeit" not in found["title"].lower()


def ingredients(db, *lines, sure=0.97):
    return printed_ingredients(
        db, parse_fields(fakes.lines(*lines, confidence=sure)), None, SETTINGS
    )


def test_ingredients_are_found_in_other_languages_and_with_one_misread_letter(db):
    assert ingredients(db, "PARACÉTAMOL 500 mg") == ["Paracetamol"]
    assert ingredients(db, "Paracetarnol") == []
    assert ingredients(db, "Paracetanol 650 mg") == ["Paracetamol"]
    assert ingredients(db, "Amoxicilline / Acide clavulanique") == [
        "Amoxicillin",
        "Clavulanic acid",
    ]


def test_look_alike_ingredients_stay_apart(db):
    assert ingredients(db, "Prednisolone 5 mg") == ["Prednisolone"]
    assert "Prednisolone" not in ingredients(db, "Prednisone 5 mg")


def test_unclear_print_and_other_words_name_no_ingredient(db):
    assert ingredients(db, "Paracetamol", sure=0.3) == []
    assert ingredients(db, "Drink cup, 100 years of quality") == []


def test_uses_come_with_their_source(db):
    known, unknown = about_ingredients(db, ["Paracetamol", "Nobody knows this"])
    assert known["uses"]
    assert known["source"]
    assert unknown == {"name": "Nobody knows this", "uses": None, "source": None}
