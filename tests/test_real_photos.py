"""One test for every photo in real_photos: the app reads it for real and gives its answer.

Run: npm run test:photos
It takes several minutes, so the other test commands leave it out. The folder name is the case.
"""

import csv
import json
from pathlib import Path

import pytest
from app.config import REPO_DIR, Settings
from app.database.connection import get_engine
from app.database.seed import PHOTO_TESTS_CSV
from app.services import ocr, verification
from app.services.headline import headline
from app.services.record import new_verification
from app.services.uploads import prepare_upload
from sqlalchemy.orm import Session

# What the first line of the result may say.
TITLES = {
    "matches-record": {"The print agrees with the record"},
    "wrong-expiry-date": {"The expiry date does not agree with the record"},
    "batch-of-another-medicine": {"The batch number does not agree with the record"},
    "misspelled-name": {"The medicine name does not agree with the record"},
    "expired": {"The print agrees with the record, but the package has expired"},
    "unknown-batch": {"The medicine is in the records, but this batch is not"},
    "other-batch-in-qr": {"The QR code and the print name different batches"},
    "blurry": {"The print is too blurry to read", "The photo is too blurry to be sure"},
    "no-batch-visible": {"No batch number was found on this side"},
    "not-a-medicine": {
        "No medicine details were found in this photo",
        "This product is not in the records",
    },
}
PHOTOS = Path(__file__).parent / "real_photos"
GENUINE, SUSPICIOUS, UNABLE = "APPEARS_GENUINE", "SUSPICIOUS", "UNABLE_TO_VERIFY"

# Case: the answer, why the app may give it, and what must differ from the record.
CASES = {
    "matches-record": (GENUINE, {"record_match"}, set()),
    "wrong-expiry-date": (SUSPICIOUS, {"record_conflict"}, {"expiry_date"}),
    "batch-of-another-medicine": (SUSPICIOUS, {"record_conflict"}, {"batch_number"}),
    "misspelled-name": (SUSPICIOUS, {"record_conflict"}, {"medicine_name"}),
    "expired": (GENUINE, {"record_match"}, set()),
    "unknown-batch": (UNABLE, {"not_confirmed"}, set()),
    "other-batch-in-qr": (SUSPICIOUS, {"qr_mismatch"}, set()),
    "blurry": (UNABLE, {"photo_unclear", "evidence_missing"}, set()),
    "no-batch-visible": (UNABLE, {"evidence_missing"}, set()),
    "not-a-medicine": (UNABLE, {"no_package", "evidence_missing", "not_confirmed"}, set()),
}
FILES = sorted(PHOTOS.glob("*/*.jpg"))

# Taken now, because conftest.py replaces the reader and the models before each test.
READER = ocr.ENGINES["rapidocr"]
SETTINGS = Settings()


def test_every_case_has_five_photos():
    counts = {case: len(list((PHOTOS / case).glob("*.jpg"))) for case in CASES}
    assert counts == dict.fromkeys(CASES, 5)
    assert {file.parent.name for file in FILES} == set(CASES)


def test_every_record_names_its_photo():
    with PHOTO_TESTS_CSV.open(encoding="utf-8", newline="") as file:
        missing = [row["photo"] for row in csv.DictReader(file) if not _exists(row["photo"])]
    assert not missing


def _exists(photo: str) -> bool:
    return (REPO_DIR / photo).is_file()


@pytest.mark.real_photos
@pytest.mark.parametrize("file", FILES, ids=lambda file: f"{file.parent.name}/{file.stem}")
def test_photo(file, monkeypatch, reference_data):
    monkeypatch.setenv("YOLO_OFFLINE", "true")
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", READER)
    case = file.parent.name
    answer, reasons, different = CASES[case]

    image = prepare_upload(file.read_bytes(), SETTINGS)
    evidence, _ = verification.gather_evidence(image, SETTINGS, {})
    with Session(get_engine()) as db:
        outcome = verification.assess(db, evidence, SETTINGS, {})
        conflicts = {item.field for item in evidence.match.conflicts} if evidence.match else set()
        record = new_verification(None, image, file.name, evidence, outcome, {}, SETTINGS)

    decision = outcome.decision
    assert decision.status == answer, decision.explanation
    assert decision.reason in reasons, decision.explanation
    assert conflicts == different, decision.explanation
    assert headline(json.loads(record.details.ai_analysis))["title"] in TITLES[case]
    if case not in {"blurry", "not-a-medicine"}:
        assert evidence.ingredients, "the active ingredient was not recognised"
    if case == "expired":
        assert "past its expiry date" in decision.warnings[0]
    if case == "blurry":
        assert "blurry" in {issue.code for issue in evidence.quality.issues}
