"""Constraints, checked on SQLite. tests/test_mysql_schema.py checks them on MySQL."""

from datetime import date

import pytest
import write_schema
import write_seeds
from app.database.connection import get_engine
from app.models import (
    Base,
    FlaggedReport,
    Manufacturer,
    Medicine,
    MedicineBatch,
    ReviewStatus,
    Role,
    User,
    Verification,
    VerificationDetail,
    VerificationFinding,
    VerificationStatus,
)
from helpers import add_user
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


@pytest.fixture
def db():
    with Session(get_engine()) as session:
        yield session


def _medicine(db) -> Medicine:
    maker = db.scalar(select(Manufacturer)) or Manufacturer(name="SAMPLE Labs")
    medicine = Medicine(medicine_name="Samplomol", maker=maker)
    db.add(medicine)
    db.flush()
    return medicine


def _verification(db, user_id) -> Verification:
    verification = Verification(
        user_id=user_id,
        actor_role=Role.CONSUMER,
        image_path="a.jpg",
        verification_status=VerificationStatus.UNABLE_TO_VERIFY,
    )
    db.add(verification)
    db.flush()
    return verification


def test_the_tables_are_those_of_the_specification():
    """The original six, the three of the addendum and those of the platform (chapter 13)."""
    assert set(Base.metadata.tables) == {
        "users", "medicines", "medicine_batches", "verifications", "verification_details",
        "flagged_reports",
        "manufacturers", "verification_findings", "audit_events",
        "active_ingredients", "medicine_ingredients", "medicine_information",
        "medicine_interactions",
        "medicine_qr_codes", "qr_scan_history",
        "medicine_price_records", "price_comparison_history",
        "rare_disease_medicines", "medicine_country_status", "medicine_availability_records",
        "expert_review_requests", "expert_review_responses", "expert_review_activity",
        "data_sources", "data_sync_logs", "notifications", "medicine_clinical_trials",
    }  # fmt: skip


def test_schema_sql_is_up_to_date():
    """If this fails: python scripts/write_schema.py"""
    assert write_schema.TARGET.read_text(encoding="utf-8") == write_schema.schema()


def test_seed_files_are_up_to_date():
    """If this fails: python scripts/write_seeds.py"""
    for name, sql in write_seeds.seeds().items():
        assert (write_seeds.FOLDER / name).read_text(encoding="utf-8") == sql, name


def test_there_is_no_pharmacist_role():
    assert [role.value for role in Role] == ["CONSUMER", "HEALTHCARE_PROFESSIONAL", "ADMIN"]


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


def test_a_check_without_an_account_is_a_consumer_check(db):
    _verification(db, None)
    db.add(
        Verification(
            user_id=None,
            actor_role=Role.ADMIN,
            image_path="a.jpg",
            verification_status=VerificationStatus.UNABLE_TO_VERIFY,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_a_manufacturer_with_medicines_cannot_be_deleted(db):
    medicine = _medicine(db)
    db.delete(medicine.maker)
    with pytest.raises(IntegrityError):
        db.flush()


def test_findings_are_of_two_kinds_and_go_with_their_check(db):
    verification = _verification(db, add_user())
    details = VerificationDetail(
        verification_id=verification.verification_id,
        yolo_detected=False,
        findings=[VerificationFinding(kind="ISSUE", description="Batch not found")],
    )
    db.add(details)
    db.flush()
    db.execute(text("DELETE FROM verification_details"))
    assert db.scalar(select(func.count()).select_from(VerificationFinding)) == 0


def test_a_finding_of_another_kind_is_rejected(db):
    verification = _verification(db, add_user())
    db.add(
        VerificationDetail(
            verification_id=verification.verification_id,
            yolo_detected=False,
            findings=[VerificationFinding(kind="RUMOUR", description="x")],
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_a_new_report_starts_as_pending(db):
    user_id = add_user()
    report = FlaggedReport(
        verification_id=_verification(db, user_id).verification_id,
        reported_by=user_id,
        reporter_role=Role.CONSUMER,
        report_reason="Looks wrong",
    )
    db.add(report)
    db.flush()
    db.refresh(report)
    assert report.review_status is ReviewStatus.PENDING
    assert report.reviewed_by is None
    assert report.reported_at is not None
