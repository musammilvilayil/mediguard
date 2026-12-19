"""Loads sample medicines and one demo account per role: python -m app.database.seed

Safe to run on every start: existing rows are never changed.
"""

import logging

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.config import REPO_DIR, get_settings
from app.database.connection import build_engine
from app.database.models import Medicine, Role, User

logger = logging.getLogger("mediguard.seed")
REFERENCE_SQL = REPO_DIR / "database" / "seed_reference_data.sql"

# The passwords are listed only in README.md. These are their Argon2id hashes.
DEMO_USERS = (
    (
        "Demo Consumer",
        "consumer@mediguard.example",
        Role.CONSUMER,
        "$argon2id$v=19$m=65536,t=3,p=4$GuXqVB1dGWNzZKuBXaaXjA"
        "$3VFNiM6Y9FDZrtMY/aPAGyuqI6KzGu69E75j26fln8U",
    ),
    (
        "Demo Pharmacist",
        "pharmacist@mediguard.example",
        Role.PHARMACIST,
        "$argon2id$v=19$m=65536,t=3,p=4$vsHvVzGhSen64VZRlq/wDQ"
        "$P27M0PhFKx8ElXS5tGN5FO4mWcM/US1kU0aWlaWalXY",
    ),
    (
        "Demo Clinician",
        "clinician@mediguard.example",
        Role.HEALTHCARE_PROFESSIONAL,
        "$argon2id$v=19$m=65536,t=3,p=4$kFAYfHG9JPAmdVs+KUFPBw"
        "$7MSFWRHXT3pzXKnLKGUw+pak7v+Vg66t1xu1iWh92go",
    ),
    (
        "Demo Admin",
        "admin@mediguard.example",
        Role.ADMIN,
        "$argon2id$v=19$m=65536,t=3,p=4$+CxliEKKX+G68fJJTNchTA"
        "$B0i4QxvSmJpU5BQuPLZiKiyYyizH2x41ksLjxJmBRis",
    ),
)


def _statements(sql: str) -> list[str]:
    lines = [line for line in sql.splitlines() if not line.lstrip().startswith("--")]
    return [statement.strip() for statement in "\n".join(lines).split(";") if statement.strip()]


def seed_reference_data(session: Session) -> bool:
    """Adds the sample medicines, unless the table already has any."""
    if session.scalar(select(func.count()).select_from(Medicine)):
        return False
    for statement in _statements(REFERENCE_SQL.read_text(encoding="utf-8")):
        session.connection().exec_driver_sql(statement)
    return True


def seed_demo_users(session: Session) -> int:
    existing = set(session.scalars(select(User.email)))
    new = [
        User(full_name=name, email=email, role=role, password_hash=password_hash)
        for name, email, role, password_hash in DEMO_USERS
        if email not in existing
    ]
    session.add_all(new)
    return len(new)


def seed(engine: Engine) -> None:
    settings = get_settings()
    if not settings.seed_demo_data or settings.app_env == "production":
        # The demo passwords are public, so these accounts must never reach production.
        logger.warning("Demo data skipped (APP_ENV=%s).", settings.app_env)
        return
    with Session(engine) as session, session.begin():
        added = seed_reference_data(session)
        logger.info("Sample medicines: %s.", "added" if added else "already present")
        logger.info("Demo accounts added: %d.", seed_demo_users(session))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    seed(build_engine(get_settings().migrator_db_url))
