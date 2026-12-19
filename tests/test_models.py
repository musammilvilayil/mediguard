"""Constraints, checked on SQLite. tests/test_mysql_schema.py checks them on MySQL."""

from datetime import date

import pytest
from app.database.connection import get_engine
from app.database.models import (
    Base,
    FlaggedReport,
    Medicine,
    MedicineBatch,
    ReviewStatus,
    User,
    Verification,
    VerificationDetail,
    VerificationStatus,
)
from helpers import add_user
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


@pytest.fixture
def db():
    with Session(get_engine()) as session:
        yield session


def _medicine(db) -> Medicine:
    medicine = Medicine(medicine_name="Samplomol", manufacturer="SAMPLE Labs")
    db.add(medicine)
    db.flush()
    return medicine


def _verification(db, user_id) -> Verification:
    verification = Verification(
        user_id=user_id,
        image_path="a.jpg",
        verification_status=VerificationStatus.UNABLE_TO_VERIFY,
    )
    db.add(verification)
    db.flush()
    return verification


def test_there_are_exactly_six_tables():
    assert set(Base.metadata.tables) == {
        "users",
        "medicines",
        "medicine_batches",
        "verifications",
        "verification_details",
        "flagged_reports",
    }


def test_email_is_unique(db):
    add_user(email="same@test.example")
    with pytest.raises(IntegrityError):
        add_user(email="same@test.example")


def test_unknown_role_is_rejected(db):
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO users (full_name, email, password_hash, role)"
                " VALUES ('x', 'x@test.example', 'x', 'SUPERUSER')"
            )
        )


def test_batch_number_is_unique_per_medicine(db):
    first, second = _medicine(db), _medicine(db)
    db.add_all(
        [
            MedicineBatch(medicine_id=first.medicine_id, batch_number="B1"),
            MedicineBatch(medicine_id=second.medicine_id, batch_number="B1"),
        ]
    )
    db.flush()
    db.add(MedicineBatch(medicine_id=first.medicine_id, batch_number="B1"))
    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize(
    ("made", "expires", "allowed"),
    [
        (date(2026, 1, 1), date(2028, 1, 1), True),
        (date(2026, 1, 1), date(2026, 1, 1), True),
        (None, date(2028, 1, 1), True),
        (date(2026, 1, 1), None, True),
        (date(2028, 1, 1), date(2026, 1, 1), False),
    ],
)
def test_expiry_cannot_be_before_manufacture(db, made, expires, allowed):
    medicine = _medicine(db)
    db.add(
        MedicineBatch(
            medicine_id=medicine.medicine_id,
            batch_number="B1",
            manufacturing_date=made,
            expiry_date=expires,
        )
    )
    if allowed:
        db.flush()
    else:
        with pytest.raises(IntegrityError):
            db.flush()


def test_foreign_keys_are_enforced(db):
    db.add(MedicineBatch(medicine_id=999, batch_number="B1"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_user_with_verifications_cannot_be_deleted(db):
    user_id = add_user()
    _verification(db, user_id)
    with pytest.raises(IntegrityError):
        db.delete(db.get(User, user_id))
        db.flush()


def test_a_verification_has_at_most_one_details_row(db):
    verification = _verification(db, add_user())
    for _ in range(2):
        db.add(
            VerificationDetail(verification_id=verification.verification_id, yolo_detected=False)
        )
    with pytest.raises(IntegrityError):
        db.flush()


def test_a_new_report_starts_as_pending(db):
    user_id = add_user()
    report = FlaggedReport(
        verification_id=_verification(db, user_id).verification_id,
        reported_by=user_id,
        report_reason="Looks wrong",
    )
    db.add(report)
    db.flush()
    db.refresh(report)
    assert report.review_status is ReviewStatus.PENDING
    assert report.reviewed_by is None
    assert report.reported_at is not None
