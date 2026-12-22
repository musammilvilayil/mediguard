"""Loads sample medicines and one demo account per role: python -m app.database.seed

Safe to run on every start: existing rows are never changed.
"""

import logging
from datetime import date
from typing import NamedTuple

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.config import REPO_DIR, Settings, get_settings
from app.database.connection import build_engine
from app.database.models import Manufacturer, Medicine, MedicineBatch, Role, User

logger = logging.getLogger("mediguard.seed")
REFERENCE_SQL = REPO_DIR / "database" / "seed_reference_data.sql"


class DemoUser(NamedTuple):
    """The password is public on purpose: the sign-in page offers it, except in production."""

    full_name: str
    email: str
    role: Role
    password: str
    password_hash: str  # Argon2id, so that starting up does not have to hash each time


DEMO_USERS = (
    DemoUser(
        "Demo Consumer",
        "consumer@mediguard.example",
        Role.CONSUMER,
        "Consumer-Demo-2026",
        "$argon2id$v=19$m=65536,t=3,p=4$GuXqVB1dGWNzZKuBXaaXjA"
        "$3VFNiM6Y9FDZrtMY/aPAGyuqI6KzGu69E75j26fln8U",
    ),
    DemoUser(
        "Demo Pharmacist",
        "pharmacist@mediguard.example",
        Role.PHARMACIST,
        "Pharmacist-Demo-2026",
        "$argon2id$v=19$m=65536,t=3,p=4$vsHvVzGhSen64VZRlq/wDQ"
        "$P27M0PhFKx8ElXS5tGN5FO4mWcM/US1kU0aWlaWalXY",
    ),
    DemoUser(
        "Demo Clinician",
        "clinician@mediguard.example",
        Role.HEALTHCARE_PROFESSIONAL,
        "Clinician-Demo-2026",
        "$argon2id$v=19$m=65536,t=3,p=4$kFAYfHG9JPAmdVs+KUFPBw"
        "$7MSFWRHXT3pzXKnLKGUw+pak7v+Vg66t1xu1iWh92go",
    ),
    DemoUser(
        "Demo Admin",
        "admin@mediguard.example",
        Role.ADMIN,
        "Admin-Demo-2026",
        "$argon2id$v=19$m=65536,t=3,p=4$+CxliEKKX+G68fJJTNchTA"
        "$B0i4QxvSmJpU5BQuPLZiKiyYyizH2x41ksLjxJmBRis",
    ),
)


class PhotoTest(NamedTuple):
    """A record for one of the real photos in samples/real, copied from the photo by eye."""

    code: str
    medicine: str
    generic: str
    maker: str
    form: str
    strength: str
    batch: str
    made: date | None
    expires: date


# They only show how a check works. They do not say that the real product is genuine.
PHOTO_TESTS = (
    PhotoTest(
        "SAMPLE-PHOTO-0001", "Cetcip 10", "Cetirizine hydrochloride", "SAMPLE Cipla",
        "Tablet", "10 mg", "DF8262", date(2008, 7, 1), date(2011, 6, 30),
    ),
    PhotoTest(
        "SAMPLE-PHOTO-0002", "Chlordiazepoxide 5", "Chlordiazepoxide", "SAMPLE Dr. Reddy's",
        "Capsule", "5 mg", "1067B", None, date(2009, 4, 30),
    ),
    # Wrong on purpose: 02/2020 is printed. It shows what a conflict looks like.
    PhotoTest(
        "SAMPLE-PHOTO-0003-WRONG-DATE", "Oxycodon-HCl Winthrop 10", "Oxycodone hydrochloride",
        "SAMPLE Zentiva", "Tablet", "10 mg", "6230058", None, date(2019, 2, 28),
    ),
)  # fmt: skip


def _statements(sql: str) -> list[str]:
    lines = [line for line in sql.splitlines() if not line.lstrip().startswith("--")]
    return [statement.strip() for statement in "\n".join(lines).split(";") if statement.strip()]


def seed_reference_data(session: Session) -> bool:
    """Adds the sample medicines, unless there are already medicines or manufacturers."""
    for model in (Medicine, Manufacturer):
        if session.scalar(select(func.count()).select_from(model)):
            return False
    for statement in _statements(REFERENCE_SQL.read_text(encoding="utf-8")):
        session.connection().exec_driver_sql(statement)
    return True


def seed_photo_tests(session: Session) -> int:
    """Adds the records for the real photos, also next to records that are already there.

    Once the manufacturer exists nothing is added again, so what an admin changed or deleted
    stays that way.
    """
    added = 0
    for test in PHOTO_TESTS:
        if session.scalar(select(Manufacturer).where(Manufacturer.name == test.maker)):
            continue
        medicine = Medicine(
            medicine_name=test.medicine,
            generic_name=test.generic,
            maker=Manufacturer(name=test.maker),
            dosage_form=test.form,
            strength=test.strength,
        )
        batch = MedicineBatch(
            medicine=medicine,
            batch_number=test.batch,
            manufacturing_date=test.made,
            expiry_date=test.expires,
            reference_code=test.code,
        )
        session.add_all((medicine, batch))
        added += 1
    return added


def seed_demo_users(session: Session) -> int:
    existing = set(session.scalars(select(User.email)))
    new = [
        User(full_name=u.full_name, email=u.email, role=u.role, password_hash=u.password_hash)
        for u in DEMO_USERS
        if u.email not in existing
    ]
    session.add_all(new)
    return len(new)


def demo_is_on(settings: Settings) -> bool:
    return settings.seed_demo_data and settings.app_env != "production"


def seed(engine: Engine) -> None:
    settings = get_settings()
    if not demo_is_on(settings):
        # The demo passwords are public, so these accounts must never reach production.
        logger.warning("Demo data skipped (APP_ENV=%s).", settings.app_env)
        return
    with Session(engine) as session, session.begin():
        added = seed_reference_data(session)
        logger.info("Sample medicines: %s.", "added" if added else "already present")
        logger.info("Records for real photos added: %d.", seed_photo_tests(session))
        logger.info("Demo accounts added: %d.", seed_demo_users(session))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    seed(build_engine(get_settings().migrator_db_url))
