import csv
import re
from pathlib import Path

import pytest
from app.config import get_settings
from app.database.connection import get_engine
from app.database.seed import DEMO_USERS, PHOTO_TESTS_CSV, seed, seed_reference_data
from app.models import (
    Manufacturer,
    Medicine,
    MedicineBatch,
    MedicineInformation,
    MedicineQrCode,
    PriceRecord,
    Role,
    User,
)
from helpers import sign_in
from sqlalchemy import func, select
from sqlalchemy.orm import Session

README = Path(__file__).resolve().parents[1] / "README.md"
DEMO_ACCOUNTS = re.findall(
    r"^\| [\w ]+ \| `(\S+@mediguard\.example)` \| `(\S+)` \|", README.read_text("utf-8"), re.M
)


def _count(model) -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(model))


def test_sample_data_is_complete_and_labelled():
    seed(get_engine())
    assert _count(Manufacturer) >= 3
    assert _count(Medicine) >= 15
    assert _count(MedicineBatch) >= 40
    with Session(get_engine()) as session:
        invented = [m for m in session.scalars(select(Medicine)) if m.is_demo]
        assert len(invented) >= 15
        assert all(m.manufacturer.startswith("SAMPLE ") for m in invented)
        # Everything else names an official source.
        assert all(m.source for m in session.scalars(select(Medicine)))
        for price in session.scalars(select(PriceRecord)):
            assert price.source.is_demo == bool(price.medicine and price.medicine.is_demo)
        assert all(
            b.reference_code.startswith("SAMPLE-") for b in session.scalars(select(MedicineBatch))
        )


def test_seeding_twice_changes_nothing():
    seed(get_engine())
    models = (User, Manufacturer, Medicine, MedicineBatch, PriceRecord, MedicineInformation)
    before = [_count(model) for model in models]
    seed(get_engine())
    assert [_count(model) for model in models] == before


def test_records_for_real_photos_join_an_older_database_and_change_nothing_in_it():
    with Session(get_engine()) as session, session.begin():
        seed_reference_data(session)
        before = {m.medicine_id: m.medicine_name for m in session.scalars(select(Medicine))}
    seed(get_engine())
    with Session(get_engine()) as session:
        after = {m.medicine_id: m.medicine_name for m in session.scalars(select(Medicine))}
    assert after.items() >= before.items()
    with PHOTO_TESTS_CSV.open(encoding="utf-8", newline="") as file:
        names = {row["medicine_name"] for row in csv.DictReader(file)}
    with Session(get_engine()) as session:
        invented = {m.medicine_id for m in session.scalars(select(Medicine)) if m.is_demo}
    assert sorted(after[i] for i in invented - before.keys()) == sorted(names)


def test_a_photo_record_that_an_admin_deleted_does_not_come_back():
    seed(get_engine())
    with Session(get_engine()) as session, session.begin():
        batch = session.scalar(select(MedicineBatch).where(MedicineBatch.batch_number == "DF8262"))
        medicine = batch.medicine
        session.delete(batch)
        session.flush()
        session.delete(medicine)
    count = _count(Medicine)
    seed(get_engine())
    assert _count(Medicine) == count


def test_one_demo_account_per_role_and_readme_passwords_work(client):
    seed(get_engine())
    assert [(user.email, user.password) for user in DEMO_USERS] == DEMO_ACCOUNTS
    roles = {
        client.get("/api/auth/me", headers=sign_in(client, email, password)).json()["role"]
        for email, password in DEMO_ACCOUNTS
    }
    assert roles == {role.value for role in Role}


def test_passwords_are_stored_as_argon2id():
    seed(get_engine())
    with Session(get_engine()) as session:
        assert all(
            user.password_hash.startswith("$argon2id$") for user in session.scalars(select(User))
        )


@pytest.mark.parametrize(
    ("name", "value"), [("APP_ENV", "production"), ("SEED_DEMO_DATA", "false")]
)
def test_demo_data_can_be_kept_out(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    seed(get_engine())
    assert _count(User) == 0
    with Session(get_engine()) as session:
        # The official reference data is no demonstration, so it stays.
        assert _count(Medicine) > 100
        assert not [m for m in session.scalars(select(Medicine)) if m.is_demo]
        assert not session.scalars(select(MedicineQrCode)).all()


@pytest.mark.parametrize("name", ["pharmacist", "reviewer"])
def test_demo_accounts_of_removed_roles_are_switched_off(client, name):
    with Session(get_engine()) as session, session.begin():
        session.add(
            User(
                full_name="Demo Old",
                email=f"{name}@mediguard.example",
                role=Role.HEALTHCARE_PROFESSIONAL,
                password_hash="x",
            )
        )
    seed(get_engine())
    with Session(get_engine()) as session:
        old = session.scalar(select(User).where(User.email == f"{name}@mediguard.example"))
        assert not old.is_active
    offered = client.get("/api/features").json()["demo_accounts"]
    assert [a["name"] for a in offered] == ["Demo Consumer", "Demo Clinician", "Demo Admin"]
