"""One test for every photo in real_photos: the app reads it for real and gives its answer.

Run: npm run test:photos
It takes several minutes, so the other test commands leave it out. The folder name is the case.
"""

import csv
from pathlib import Path

import pytest
from app.config import REPO_DIR, Settings
from app.database.connection import get_engine
from app.database.seed import PHOTO_TESTS_CSV, seed_photo_tests, seed_reference_data
from app.services import ocr, verification
from app.services.uploads import prepare_upload
from sqlalchemy.orm import Session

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
    "other-batch-in-qr": (UNABLE, {"qr_mismatch"}, set()),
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
def test_photo(file, monkeypatch):
    monkeypatch.setenv("YOLO_OFFLINE", "true")
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", READER)
    case = file.parent.name
    answer, reasons, different = CASES[case]

    evidence, _ = verification.gather_evidence(
        prepare_upload(file.read_bytes(), SETTINGS), SETTINGS, {}
    )
    with Session(get_engine()) as db:
        seed_reference_data(db)
        seed_photo_tests(db)
        outcome = verification.assess(db, evidence, SETTINGS, {})
        conflicts = {item.field for item in evidence.match.conflicts} if evidence.match else set()

    decision = outcome.decision
    assert decision.status == answer, decision.explanation
    assert decision.reason in reasons, decision.explanation
    assert conflicts == different, decision.explanation
    if case == "expired":
        assert "past its expiry date" in decision.warnings[0]
    if case == "blurry":
        assert "blurry" in {issue.code for issue in evidence.quality.issues}
