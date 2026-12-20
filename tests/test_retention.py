"""Old photos and the text read from them are deleted. Results are kept."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from app.config import get_settings
from app.database.connection import get_engine
from app.database.models import (
    FlaggedReport,
    Manufacturer,
    Medicine,
    MedicineBatch,
    ReviewStatus,
    Role,
    User,
    Verification,
    VerificationDetail,
    VerificationStatus,
)
from app.services import retention
from app.services.retention import clear_old_checks
from helpers import add_user, sign_in
from sample_images import package_photo, to_bytes
from sqlalchemy import select
from sqlalchemy.orm import Session

NOW = datetime(2027, 6, 1, 12, tzinfo=UTC)
ANALYSIS = {
    "version": 1,
    "reason": "conflict",
    "explanation": "Samplomol 500 differs in its expiry date.",
    "warnings": ["The expiry date 02/2026 has passed."],
    "steps": {"quality": "passed"},
    "quality": {
        "usable": True, "width": 1600, "height": 1200, "sharpness": 0.3, "brightness": 120.0,
        "contrast": 40.0, "glare_ratio": 0.0, "issues": [],
    },
    "fields": [
        {
            "field": "expiry_date", "status": "conflicting", "read": "02/2026",
            "reference": "02/2028", "note": "Differs from 02/2028.", "readable": True,
            "area": [[0.1, 0.1]],
        }
    ],
    "detection": {"method": "regions"},
    "ocr": {"lines": [{"text": "Samplomol 500", "confidence": 0.99}]},
    "cnn": {"available": False},
    "timings_ms": {"ocr": 900},
}  # fmt: skip


@pytest.fixture
def db():
    with Session(get_engine()) as session:
        yield session


@pytest.fixture
def settings():
    return get_settings()


def add_check(db, settings, user_id: int, days_old: int, name: str = "a") -> Verification:
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    (settings.storage_dir / f"{name}.jpg").write_bytes(to_bytes(package_photo(0, 640, 480)))
    maker = db.scalar(select(Manufacturer)) or Manufacturer(name="SAMPLE")
    medicine = Medicine(medicine_name="Samplomol 500", maker=maker)
    batch = MedicineBatch(medicine=medicine, batch_number=f"SMP-{name}")
    db.add(batch)
    db.flush()
    check = Verification(
        user_id=user_id,
        actor_role=Role.CONSUMER,
        batch_id=batch.batch_id,
        image_path=f"{name}.jpg",
        verification_status=VerificationStatus.SUSPICIOUS,
        verification_date=(NOW - timedelta(days=days_old)).replace(tzinfo=None),
        details=VerificationDetail(
            ocr_medicine_name="Samplomol 500",
            ocr_batch_number=f"SMP-{name}",
            ocr_expiry_date=datetime(2026, 2, 28).date(),
            yolo_detected=False,
            database_match=False,
            ai_analysis=json.dumps(ANALYSIS),
        ),
    )
    db.add(check)
    db.commit()
    return check


def test_only_old_checks_are_cleared_and_their_results_stay(db, settings):
    user = add_user()
    old, recent = add_check(db, settings, user, 91, "old"), add_check(db, settings, user, 89, "new")
    assert clear_old_checks(db, settings, NOW) == 1
    assert {f.name for f in settings.storage_dir.iterdir()} == {"new.jpg"}
    db.expire_all()
    assert recent.details.ocr_medicine_name == "Samplomol 500"
    assert old.verification_status is VerificationStatus.SUSPICIOUS
    everything = str([vars(old), vars(old.details)])
    for read in ("Samplomol", "SMP-", "02/2026", "02/2028", "2026, 2"):
        assert read not in everything
    assert old.batch_id is None
    assert clear_old_checks(db, settings, NOW) == 0


@pytest.mark.parametrize("status", list(ReviewStatus))
def test_a_check_is_kept_while_its_report_is_open(db, settings, status):
    user = add_user()
    check = add_check(db, settings, user, 200)
    db.add(
        FlaggedReport(
            verification_id=check.verification_id,
            reported_by=user,
            reporter_role=Role.CONSUMER,
            report_reason="Looks odd",
            review_status=status,
        )
    )
    db.commit()
    is_open = status in (ReviewStatus.PENDING, ReviewStatus.UNDER_REVIEW)
    assert clear_old_checks(db, settings, NOW) == (0 if is_open else 1)
    assert (settings.storage_dir / "a.jpg").exists() is is_open


def test_zero_days_keeps_everything(db, settings):
    add_check(db, settings, add_user(), 4000)
    kept = settings.model_copy(update={"retention_days": 0})
    assert clear_old_checks(db, kept, NOW) == 0


def test_a_photo_that_cannot_be_deleted_is_tried_again(db, settings, monkeypatch):
    user = add_user()
    for number in range(5):
        add_check(db, settings, user, 100, f"n{number}")
    monkeypatch.setattr(retention, "_BATCH", 2)
    monkeypatch.setattr(retention, "delete_image", lambda name, _settings: name != "n1.jpg")
    assert clear_old_checks(db, settings, NOW) == 4
    left = db.scalars(select(Verification.image_path).where(Verification.image_path != "")).all()
    assert left == ["n1.jpg"]


def test_the_website_gets_a_clear_answer_about_a_cleared_check(client, db, settings):
    user = add_user()
    check = add_check(db, settings, user, 100)
    headers = sign_in(client, "consumer@test.example")
    address = f"/api/verifications/{check.verification_id}"
    before = client.get(address, headers=headers).json()
    assert before["cleared"] is False
    assert before["clear_date"] == (NOW - timedelta(days=10)).isoformat().replace("+00:00", "Z")

    clear_old_checks(db, settings, NOW)
    after = client.get(address, headers=headers).json()
    assert after["cleared"] is True
    assert after["clear_date"] is None
    assert after["verification_status"] == "SUSPICIOUS"
    assert "deleted on schedule" in after["explanation"]
    assert client.get(f"{address}/image", headers=headers).status_code == 404
    row = client.get("/api/verifications/history", headers=headers).json()["items"][0]
    assert (row["cleared"], row["ocr_medicine_name"]) == (True, None)
    assert row["conflicts"] == ["expiry_date"]
    for kind in ("csv", "pdf"):
        answer = client.get(f"/api/verifications/export?format={kind}", headers=headers)
        assert answer.status_code == 200
    db.get(User, user).role = Role.ADMIN
    db.commit()
    assert client.get(address, headers=headers).json()["analysis"]["ocr"] is None
    assert client.get("/api/stats", headers=headers).status_code == 200
