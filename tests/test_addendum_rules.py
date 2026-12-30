"""Misspellings, contradictions, corrections by hand and findings (X5, X7, X8 of the addendum)."""

from datetime import date

import fakes
import pytest
from app.config import Settings
from app.database.connection import get_engine
from app.database.seed import seed_reference_data
from app.services import edits
from app.services.classifier import UNAVAILABLE, ClassifierResult
from app.services.decision import Doubts, decide, recommendation
from app.services.detection import Box, DetectionResult
from app.services.findings import collect, confidence
from app.services.matching import Match, match_package
from app.services.parsing import TextLine, parse_fields
from app.services.qr_decoder import QrResult, parse_payload
from app.services.quality import QualityReport
from sqlalchemy.orm import Session

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)
TODAY = date(2026, 12, 20)
BOX = DetectionResult("opencv", Box(0, 0, 10, 10))
GOOD = QualityReport(1600, 1200, 130, 120, 40, 0.0, ())
MAKER = "Mfg by SAMPLE Northfield Labs"


@pytest.fixture
def db():
    with Session(get_engine()) as session:
        seed_reference_data(session)
        yield session


def read(*texts, sure=0.97):
    return parse_fields(fakes.lines(*texts, confidence=sure))


def judge(db, text, *, doubts=None, qr=QrResult(), cnn=UNAVAILABLE, edited=None, match=None):  # noqa: B008
    match = match or match_package(db, text, SETTINGS)
    doubts = doubts or Doubts()
    decision = decide(GOOD, BOX, match, cnn, SETTINGS, TODAY, doubts)
    found = collect(
        quality=GOOD, detection=BOX, text=text, qr=qr, match=match, cnn=cnn, doubts=doubts,
        edited=edited or {}, settings=SETTINGS, today=TODAY,
    )  # fmt: skip
    issues = [item.description for item in found if item.kind == "ISSUE"]
    evidence = [item.description for item in found if item.kind == "EVIDENCE"]
    return decision, issues, evidence, match


def mentions(sentences: list[str], *words: str) -> bool:
    return any(all(word in sentence for word in words) for sentence in sentences)


# --- Spelling ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["Samplomoll 500", "Samplonol 500", "Sampomol 500"])
def test_a_near_miss_is_a_possible_misspelling(db, name):
    decision, issues, _, match = judge(db, read(name, "BATCH SMP2401A", "EXP 02/2028"))
    assert match.misspelling_of == "Samplomol 500"
    assert mentions(issues, "Possible misspelling of Samplomol 500")
    assert decision.status == "UNABLE_TO_VERIFY"


def test_a_certain_misspelling_with_the_right_batch_is_suspicious(db):
    decision, issues, _, _ = judge(
        db, read("Samplomoll 500", "BATCH SMP2401A", "EXP 02/2028", sure=0.995)
    )
    assert (decision.status, decision.reason) == ("SUSPICIOUS", "record_conflict")
    assert mentions(issues, "Possible misspelling of Samplomol 500", "batch number belongs")


def test_a_similar_brand_without_a_recorded_batch_is_not_suspicious(db):
    """It may simply be another medicine that the records do not know."""
    decision, _, _, _ = judge(db, read("Samplomoll 500", "BATCH ZZ999", "EXP 02/2028", sure=0.999))
    assert decision.status == "UNABLE_TO_VERIFY"


@pytest.mark.parametrize("name", ["Samplomo1 500", "SAMPL0MOL 500"])
def test_letters_that_look_alike_are_a_reading_error(db, name):
    _, _, _, match = judge(db, read(name, "BATCH SMP2401A", sure=0.999))
    assert match.misspelling_of is None
    assert match.status("medicine_name") is Match.PARTIAL


def test_a_very_different_name_is_not_called_a_misspelling(db):
    _, issues, _, match = judge(db, read("Somethingelse 20", "BATCH SMP2401A"))
    assert match.misspelling_of is None
    assert mentions(issues, "Medicine name", "not in the records")


# --- Manufacturer and strength --------------------------------------------------------------


@pytest.mark.parametrize(
    ("line", "status"),
    [
        (MAKER, "exact"),
        ("Manufactured by: Northfield Laboratories Pvt Ltd", "exact"),
        ("Mfg by SAMPLE Northfeild Labs", "partial"),
        ("Mfg by SAMPLE Riverbend Pharma", "conflicting"),
        ("Marketed by SAMPLE Riverbend Pharma", "partial"),  # the seller may be another company
        ("SAMPLE Riverbend Pharma", "partial"),
        ("Keep away from children", "unavailable"),
    ],
)
def test_manufacturer_comparison(db, line, status):
    text = read("Samplomol 500", "BATCH SMP2401A", "EXP 02/2028", line)
    assert match_package(db, text, SETTINGS).status("manufacturer") == status


def test_maker_and_seller_together_match_the_record(db):
    text = read("Samplomol 500", "Marketed by Riverbend Pharma", MAKER, "BATCH SMP2401A")
    assert match_package(db, text, SETTINGS).status("manufacturer") is Match.EXACT


@pytest.mark.parametrize(
    ("line", "status"),
    [
        ("Composition: Paracetamol 500 mg", "exact"),
        ("Strength: 0.5 g", "exact"),
        ("Strength: 250 mg", "conflicting"),
        ("250 mg tablets", "partial"),  # without a label it could be something else
    ],
)
def test_strength_comparison(db, line, status):
    text = read("Samplomol 500", "BATCH SMP2401A", line)
    assert match_package(db, text, SETTINGS).status("composition") == status


def test_company_wording_never_makes_a_package_genuine(db):
    """ "Pharma", "Labs" or "Ltd" on a package is only a note (X5)."""
    for lines in (
        ("Northfield Pharma Labs Ltd",),
        ("Unknownol 20", "Best Pharma Healthcare Pvt Ltd", "EXP 02/2028"),
        ("Samplomol 500", MAKER, "Riverbend Pharma Ltd"),
    ):
        decision, *_ = judge(db, read(*lines))
        assert decision.status == "UNABLE_TO_VERIFY"
    _, _, evidence, _ = judge(db, read("Unknownol 20", "Best Pharma Pvt Ltd"))
    assert mentions(evidence, "Best Pharma", "proves nothing")


# --- Dates ----------------------------------------------------------------------------------


def test_expired_is_an_issue_even_when_everything_matches(db):
    decision, issues, _, _ = judge(
        db, read("Samplomol 500", "BATCH SMP2100X", "MFG 02/2021 EXP 01/2024")
    )
    assert decision.status == "APPEARS_GENUINE"
    assert issues[0] == "This package is past its expiry date."
    assert "ask a pharmacist" in recommendation(decision.status, expired=True)


def test_expiry_before_manufacture_is_suspicious_without_any_record(db):
    doubts = Doubts(dates_contradict=True)
    decision, issues, _, _ = judge(
        db, read("Somethingelse", "BATCH ZZ999", "MFG 03/2028 EXP 02/2025"), doubts=doubts
    )
    assert (decision.status, decision.reason) == ("SUSPICIOUS", "dates_contradict")
    assert "The package says that it expires before it was made." in issues


def test_a_date_without_a_label_never_makes_a_package_suspicious(db):
    decision, issues, _, match = judge(db, read("Samplomol 500", "BATCH SMP2401A", "02/2030"))
    assert match.status("expiry_date") is Match.PARTIAL
    assert decision.status == "UNABLE_TO_VERIFY"
    assert mentions(issues, "Expiry date", "02/2030", "29 Feb 2028")


def test_missing_key_fields_are_issues(db):
    _, issues, _, _ = judge(db, read("Samplomol 500"))
    assert "No batch number could be read." in issues
    assert "The expiry date could not be read." in issues


# --- QR code --------------------------------------------------------------------------------


def test_another_batch_in_the_qr_code_is_a_material_conflict(db):
    text = read("Samplomol 500", "BATCH SMP2401A", "EXP 02/2028")
    qr = parse_payload("batch=ZZZ999")
    assert judge(db, text)[0].status == "APPEARS_GENUINE"
    decision, issues, evidence, _ = judge(
        db, text, qr=qr, doubts=Doubts(other_batch_in_qr=qr.batch)
    )
    assert (decision.status, decision.reason) == ("SUSPICIOUS", "qr_mismatch")
    assert mentions(issues, "QR code", "ZZZ999", "SMP2401A")
    assert mentions(evidence, "QR code decoded", "does not prove")


# --- Corrections by hand ----------------------------------------------------------------------


def corrected(db, lines, typed, **options):
    own = read(*lines, **options)
    before = match_package(db, own, SETTINGS)
    own = edits.settle_name(own, before)
    final, changed = edits.apply(own, typed, SETTINGS)
    match, against = edits.match_with_edits(db, own, final, before, changed, SETTINGS)
    doubts = Doubts(edited_against_photo=against)
    return *judge(db, final, match=match, doubts=doubts, edited=changed), changed


COMPLETE = ("Samplomol 500", "BATCH SMP2401A", "MFG 03/2025 EXP 02/2028")


def test_unchanged_form_fields_are_not_edits(db):
    typed = {
        "medicine_name": "samplomol  500",
        "batch_number": "SMP-2401A",
        "expiry_date": "FEB 2028",
        "manufacturer": "",
    }
    decision, _, _, _, changed = corrected(db, COMPLETE, typed)
    assert changed == {}
    assert decision.status == "APPEARS_GENUINE"


def test_filling_in_what_the_photo_does_not_show(db):
    decision, _, evidence, match, changed = corrected(db, COMPLETE[:2], {"expiry_date": "02/2028"})
    assert changed == {"expiry_date": None}
    assert decision.status == "APPEARS_GENUINE"
    assert match.field("expiry_date").source == "typed"
    assert "The expiry date was typed in by hand." in evidence


def test_correcting_a_lookalike_letter_is_fine(db):
    decision, _, evidence, _, changed = corrected(
        db, ("Samplomol 500", "BATCH SMP24O1A", "EXP 02/2028"), {"batch_number": "SMP2401A"}
    )
    assert changed == {"batch_number": "SMP24O1A"}
    assert decision.status == "APPEARS_GENUINE"
    assert mentions(evidence, "batch number", "SMP24O1A")


@pytest.mark.parametrize(
    ("lines", "typed"),
    [
        (("Samplomol 500", "BATCH SMP2401A", "EXP 02/2030"), {"expiry_date": "02/2028"}),
        (("Samplomol 500", "BATCH ZZZ9999", "EXP 02/2028"), {"batch_number": "SMP2401A"}),
        (("Samplomol 650", "BATCH SMP2401A", "EXP 02/2028"), {"medicine_name": "Samplomol 500"}),
    ],
)
def test_typing_over_clear_print_cannot_make_a_package_genuine(db, lines, typed):
    decision, issues, _, _, _ = corrected(db, lines, typed)
    assert (decision.status, decision.reason) == ("UNABLE_TO_VERIFY", "edited")
    assert mentions(issues, "changed by hand", "the photo clearly shows")


def test_a_typing_error_does_not_make_a_package_suspicious(db):
    decision, issues, _, _, _ = corrected(db, COMPLETE, {"expiry_date": "02/2038"})
    assert decision.status == "UNABLE_TO_VERIFY"
    assert mentions(issues, "02/2038", "The photo shows “02/2028”")


def test_a_typed_difference_counts_when_the_photo_shows_nothing(db):
    decision, *_ = corrected(db, COMPLETE[:2], {"expiry_date": "02/2030"})
    assert (decision.status, decision.reason) == ("SUSPICIOUS", "record_conflict")


# --- Confidence, the visual score and wording ----------------------------------------------------


def test_confidence_says_how_much_could_be_compared(db):
    def of(*lines, **options):
        return confidence(GOOD, match_package(db, read(*lines, **options), SETTINGS))

    complete = of(*COMPLETE, MAKER)
    assert 95 <= complete <= 100
    assert of("Samplomol 500", "BATCH SMP2401A") < of(*COMPLETE) < complete
    assert of("Samplomol 500", "BATCH ZZZ9999", "EXP 02/2028") < 60
    assert of() == 10  # only the photo itself is good
    assert confidence(GOOD, None) == 0


def test_gemini_can_only_make_the_visual_check_stricter(db):
    text = read(*COMPLETE)
    cnn = ClassifierResult(True, 0.3, "efficientnet_b0", "1")
    bad = ClassifierResult(True, 0.6, "efficientnet_b0", "1")

    def status(result, suspicion):
        return judge(db, text, cnn=result, doubts=Doubts(ai_suspicion=suspicion))[0].status

    assert status(cnn, None) == "APPEARS_GENUINE"
    assert status(cnn, 0.9) == "UNABLE_TO_VERIFY"
    assert status(bad, 0.0) == "UNABLE_TO_VERIFY"
    assert status(UNAVAILABLE, 1.0) == "APPEARS_GENUINE"  # never alone


def test_recommendations_never_say_to_take_or_throw_away():
    for status in ("APPEARS_GENUINE", "SUSPICIOUS", "UNABLE_TO_VERIFY"):
        for expired in (True, False):
            text = recommendation(status, expired=expired).lower()
            assert "pharmacist" in text
            for word in ("discard", "throw", "dispose", "safe to", "you can take"):
                assert word not in text


def test_an_unclear_reading_is_not_compared(db):
    line = TextLine("Mfg by SAMPLE Riverbend Pharma", 0.4, 0, 400, 100, 420)
    text = parse_fields([*fakes.lines(*COMPLETE), line])
    assert match_package(db, text, SETTINGS).status("manufacturer") is Match.UNAVAILABLE
