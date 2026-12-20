"""The evaluation tools, without running a model."""

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "scripts"))

import drawn_boxes
import evaluate
import evaluation_report
from fakes import lines


def test_a_share_comes_with_its_uncertainty():
    # Known values for the 95% Wilson interval.
    assert evaluate.rate(8, 10) == {
        "hits": 8, "of": 10, "share": 0.8, "low": 0.4902, "high": 0.9433,
    }  # fmt: skip
    assert evaluate.rate(0, 20)["low"] == 0
    assert evaluate.rate(0, 20)["high"] == pytest.approx(0.1611, abs=1e-3)
    assert evaluate.rate(0, 0)["share"] is None


@pytest.mark.parametrize(
    ("listing", "brand"),
    [
        ("BUSCOPAN*6SUPP 10MG", "buscopan"),
        ("ACTIGRIP GIORNO NOTTE*12CPR", "actigrip giorno notte"),
        ("DATIF PC 90 COMPRESSE DA 300 MG", "datif"),
    ],
)
def test_brands_come_from_the_shop_listing(listing, brand):
    assert evaluate.brand_of(listing) == brand


def test_the_drawn_boxes_are_the_same_every_time():
    def once():
        rng = np.random.default_rng(5)
        box = drawn_boxes.random_box(rng)
        return box, drawn_boxes.draw(box, rng, hard=True, short_side=300)

    (box, photo), (same_box, same_photo) = once(), once()
    assert box == same_box
    assert photo.lines == same_photo.lines
    assert (photo.pixels == same_photo.pixels).all()
    assert photo.pixels.shape == (300, 400, 3)
    assert box.batch in photo.lines[2]


def test_months_roll_over_into_the_next_year():
    assert drawn_boxes.add_months(date(2026, 11, 1), 3) == date(2027, 2, 1)
    assert drawn_boxes.add_months(date(2026, 1, 1), -1) == date(2025, 12, 1)


def test_reading_is_compared_field_by_field():
    from app.services.ocr import parse_fields

    box = drawn_boxes.Box("Belafen 20", "AB1234", date(2025, 3, 1), date(2028, 2, 1))
    printed = ("Belafen 20", "Batch No. AB1234", "MFG 03/2025", "EXP 02/2028")
    right = evaluate._compare(box, printed, parse_fields(lines(*printed)))
    assert all(right[field] for field in ("name", "batch", "mfg", "expiry"))
    assert right["wrong_characters"] == right["wrong_words"] == 0

    read = parse_fields(lines("Belafen 20", "Batch No. AB1284", "MFG 03/2025", "EXP 02/2023"))
    wrong = evaluate._compare(box, printed, read)
    assert (wrong["batch"], wrong["batch_wrong"]) == (False, True)
    assert (wrong["expiry"], wrong["expiry_wrong"]) == (False, True)
    assert wrong["wrong_characters"] == 2
    assert wrong["wrong_words"] == 2

    nothing = evaluate._compare(box, printed, parse_fields([]))
    assert nothing["batch"] is nothing["batch_wrong"] is False
    assert nothing["wrong_characters"] == nothing["characters"]


def test_without_results_the_report_claims_nothing(tmp_path):
    target = tmp_path / "EVALUATION.md"
    evaluation_report.write_report(tmp_path, target)
    text = target.read_text(encoding="utf-8")
    assert text.count("**Not trained**") == len(evaluation_report.MODELS)
    assert text.count("**Not measured") == len(evaluation_report.SECTIONS)
    assert "%" not in text.replace("95% confidence", "")


def test_training_results_appear_in_the_report(tmp_path):
    from training.common import binary_metrics, save_json

    test = binary_metrics([1, 0, 1, 0], [0.9, 0.2, 0.3, 0.1], 0.5)
    report = {
        "test": test,
        "photos": {"test": 4},
        "run": {"command": "npm run train -- cnn"},
        "unseen_source": {"one": test, "two": {"skipped": "only one class"}},
    }
    save_json(tmp_path / "efficientnet_b0.json", report)
    evaluation_report.write_report(tmp_path, tmp_path / "EVALUATION.md")
    text = (tmp_path / "EVALUATION.md").read_text(encoding="utf-8")
    assert "precision 1.0, recall 0.5" in text
    assert "on 4 test photos" in text
    assert "Source never seen" in text
    assert "only one class" in text
