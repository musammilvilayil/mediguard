"""Loads the reference data and, except in production, sample medicines and demo accounts:
python -m app.database.seed

Safe to run on every start: what an admin changed stays as it is.
"""

import csv
import logging
from datetime import date
from typing import NamedTuple

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.config import REPO_DIR, Settings, get_settings
from app.database.connection import build_engine
from app.database.seed_platform import (
    complete_older_records,
    seed_demo_products,
    seed_reference_files,
    seed_sources,
)
from app.models import Manufacturer, Medicine, MedicineBatch, Role, User

logger = logging.getLogger("mediguard.seed")
REFERENCE_SQL = REPO_DIR / "database" / "demo" / "sample_medicines.sql"
# Records for the real photos in datasets/medicine_images/real and tests/real_photos, copied from
# them by eye. They only show how a check works, and do not say that a real product is genuine. The
# endings -WRONG-DATE, -WRONG-MEDICINE and -OTHER-SPELLING mark what is different on purpose.
PHOTO_TESTS_CSV = REPO_DIR / "database" / "seed_photo_tests.csv"


class DemoUser(NamedTuple):
    """The password is public on purpose: the sign-in page offers it, except in production."""

    full_name: str
    email: str
    role: Role
    password: str
    password_hash: str  # Argon2id, so that starting up does not have to hash each time
    designation: str | None = None
    organisation: str | None = None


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
        "Demo Clinician",
        "clinician@mediguard.example",
        Role.HEALTHCARE_PROFESSIONAL,
        "Clinician-Demo-2026",
        "$argon2id$v=19$m=65536,t=3,p=4$kFAYfHG9JPAmdVs+KUFPBw"
        "$7MSFWRHXT3pzXKnLKGUw+pak7v+Vg66t1xu1iWh92go",
        "Clinical reviewer (demonstration)",
        "Demo Hospital",
    ),
    # A second one, so that an admin can give a request to somebody else.
    DemoUser(
        "Demo Reviewer",
        "reviewer@mediguard.example",
        Role.HEALTHCARE_PROFESSIONAL,
        "Reviewer-Demo-2026",
        "$argon2id$v=19$m=65536,t=3,p=4$jMADodZDw51XWesk/jSbag"
        "$CbraMwYmPnLSUoCAgjVTp/bE+m+lS/iaol5wlWpu3e4",
        "Package reviewer (demonstration)",
        "Demo Clinic",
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

    Once a manufacturer exists nothing is added for it, so what an admin changed or deleted
    stays that way. Returns the number of new batches.
    """
    known = set(session.scalars(select(Manufacturer.name)))
    makers: dict[str, Manufacturer] = {}
    medicines: dict[str, Medicine] = {}
    added = 0
    with PHOTO_TESTS_CSV.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            maker, name = row["manufacturer"], row["medicine_name"]
            if maker in known:
                continue
            if maker not in makers:
                makers[maker] = Manufacturer(name=maker)
            if name not in medicines:
                medicines[name] = Medicine(
                    medicine_name=name,
                    generic_name=row["generic_name"],
                    maker=makers[maker],
                    dosage_form=row["dosage_form"],
                    strength=row["strength"],
                    release_type=row["release_type"] or None,
                )
                session.add(medicines[name])
            if not row["batch_number"]:
                continue  # for the photos whose batch the records do not know
            made = row["manufacturing_date"]
            session.add(
                MedicineBatch(
                    medicine=medicines[name],
                    batch_number=row["batch_number"],
                    manufacturing_date=date.fromisoformat(made) if made else None,
                    expiry_date=date.fromisoformat(row["expiry_date"]),
                    reference_code=row["reference_code"],
                )
            )
            added += 1
    return added


def rename_old_demo_account(session: Session) -> None:
    """The demo account of the former pharmacist role becomes the second reviewer, with its
    history. Its old password was public too."""
    old = session.scalar(select(User).where(User.email == "pharmacist@mediguard.example"))
    new = next(user for user in DEMO_USERS if user.email == "reviewer@mediguard.example")
    if old and not session.scalar(select(User.user_id).where(User.email == new.email)):
        old.full_name, old.email, old.password_hash = new.full_name, new.email, new.password_hash
        old.designation, old.organisation = new.designation, new.organisation
        session.flush()


def seed_demo_users(session: Session) -> int:
    existing = set(session.scalars(select(User.email)))
    new = [
        User(
            full_name=u.full_name,
            email=u.email,
            role=u.role,
            password_hash=u.password_hash,
            designation=u.designation,
            organisation=u.organisation,
        )
        for u in DEMO_USERS
        if u.email not in existing
    ]
    session.add_all(new)
    for demo in DEMO_USERS:  # accounts from before there was a designation
        if demo.designation and demo.email in existing:
            user = session.scalar(select(User).where(User.email == demo.email))
            user.designation = user.designation or demo.designation
            user.organisation = user.organisation or demo.organisation
    return len(new)


def demo_is_on(settings: Settings) -> bool:
    return settings.seed_demo_data and settings.app_env != "production"


def seed(engine: Engine) -> None:
    settings = get_settings()
    # The demo passwords are public, so these accounts must never reach production.
    demo = demo_is_on(settings)
    if not demo:
        logger.warning("Demo data skipped (APP_ENV=%s).", settings.app_env)
    with Session(engine) as session, session.begin():
        seed_sources(session)
        if demo:
            added = seed_reference_data(session)
            logger.info("Sample medicines: %s.", "added" if added else "already present")
            logger.info("Records for real photos added: %d.", seed_photo_tests(session))
        complete_older_records(session)
        if demo:
            logger.info("Demonstration codes added: %d.", seed_demo_products(session))
        logger.info("Official reference records added: %d.", seed_reference_files(session))
        if demo:
            rename_old_demo_account(session)
            logger.info("Demo accounts added: %d.", seed_demo_users(session))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    seed(build_engine(get_settings().migrator_db_url))
