"""Runs on the MySQL container: docker compose up -d mysql, then npm run test:mysql.

Uses two temporary databases and drops them afterwards. mediguard_db is never changed.
"""

import os
import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from app.config import BACKEND_DIR, REPO_DIR, get_settings
from app.database.connection import build_engine
from app.models import Base
from dotenv import dotenv_values
from sqlalchemy import URL, text
from sqlalchemy.exc import DatabaseError, IntegrityError

pytestmark = pytest.mark.mysql

TABLES = set(Base.metadata.tables)
# What must be the same in schema.sql and the migration. Constraint names are left out
# because MySQL generates them.
STRUCTURE = {
    "columns": """
        SELECT table_name, column_name, column_type, is_nullable, column_default, extra,
               column_key, collation_name
        FROM information_schema.columns WHERE table_schema = :db""",
    "indexes": """
        SELECT table_name, non_unique, seq_in_index, column_name, index_name
        FROM information_schema.statistics WHERE table_schema = :db""",
    "foreign keys": """
        SELECT table_name, column_name, referenced_table_name, referenced_column_name
        FROM information_schema.key_column_usage
        WHERE table_schema = :db AND referenced_table_name IS NOT NULL""",
    "checks": """
        SELECT check_clause FROM information_schema.check_constraints
        WHERE constraint_schema = :db""",
    "engines": """
        SELECT table_name, engine FROM information_schema.tables WHERE table_schema = :db""",
}


def _url(user: str, password_name: str, database: str | None = None) -> URL:
    env = dotenv_values(REPO_DIR / ".env")
    return URL.create(
        "mysql+pymysql",
        username=user,
        password=env[password_name],
        host="127.0.0.1",
        port=int(os.environ.get("MYSQL_PORT") or env.get("MYSQL_PORT") or 3307),
        database=database,
    )


def _structure(connection, database: str) -> dict[str, set]:
    return {
        name: {tuple(row) for row in connection.execute(text(query), {"db": database})}
        for name, query in STRUCTURE.items()
    }


@pytest.fixture(scope="module")
def root():
    engine = build_engine(_url("root", "MYSQL_ROOT_PASSWORD"))
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        yield connection
    engine.dispose()


@pytest.fixture(scope="module")
def databases(root):
    """`by_sql` is created from schema.sql and `by_alembic` by the migration."""
    suffix = uuid.uuid4().hex[:8]
    names = {
        key: f"mediguard_test_{key}_{suffix}" for key in ("by_sql", "by_alembic", "alembic_meta")
    }
    try:
        for name in names.values():
            root.exec_driver_sql(
                f"CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
        yield names
    finally:
        for name in names.values():
            root.exec_driver_sql(f"DROP DATABASE IF EXISTS {name}")


@pytest.fixture
def alembic_config(databases, monkeypatch):
    url = _url("root", "MYSQL_ROOT_PASSWORD", databases["by_alembic"])
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    monkeypatch.setenv("MYSQL_META_DATABASE", databases["alembic_meta"])
    get_settings.cache_clear()
    return Config(BACKEND_DIR / "alembic.ini")


def test_migration_creates_exactly_these_tables(root, databases, alembic_config):
    command.upgrade(alembic_config, "head")
    tables = root.exec_driver_sql(f"SHOW TABLES FROM {databases['by_alembic']}").scalars()
    assert set(tables) == TABLES


def test_schema_sql_matches_the_migration(root, databases, alembic_config):
    command.upgrade(alembic_config, "head")
    sql = (
        (REPO_DIR / "database" / "schema.sql")
        .read_text("utf-8")
        .replace("mediguard_db", databases["by_sql"])
    )
    body = "\n".join(line for line in sql.splitlines() if not line.startswith("--"))
    for statement in filter(None, map(str.strip, body.split(";"))):
        root.exec_driver_sql(statement)

    # The seed files load into these tables, in the order of the README.
    for name in ("medicines", "qr_data", "price_data", "rare_medicines"):
        seed = (REPO_DIR / "database" / f"seed_{name}.sql").read_text("utf-8")
        seed = seed.replace("USE mediguard_db", f"USE {databases['by_sql']}")
        for statement in seed.split(";\n"):
            lines = [x for x in statement.splitlines() if not x.startswith("--")]
            if "".join(lines).strip():
                root.exec_driver_sql("\n".join(lines).replace("%", "%%"))
    trials = root.exec_driver_sql(
        f"SELECT count(*) FROM {databases['by_sql']}.medicine_clinical_trials"
    )
    assert trials.scalar() > 100

    by_sql = _structure(root, databases["by_sql"])
    by_alembic = _structure(root, databases["by_alembic"])
    foreign_keys = sum(len(table.foreign_keys) for table in Base.metadata.tables.values())
    assert len(by_sql["foreign keys"]) == foreign_keys
    assert {engine for _, engine in by_sql["engines"]} == {"InnoDB"}
    for part in STRUCTURE:
        assert by_sql[part] == by_alembic[part], part


def test_models_match_the_migration(alembic_config):
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)  # raises if the models would need another migration


def test_mysql_enforces_the_constraints(root, databases, alembic_config):
    command.upgrade(alembic_config, "head")
    db = databases["by_alembic"]
    root.exec_driver_sql(f"INSERT INTO {db}.manufacturers (manufacturer_id, name) VALUES (1, 'y')")
    root.exec_driver_sql(
        f"INSERT INTO {db}.medicines (medicine_id, medicine_name, manufacturer_id)"
        " VALUES (1, 'x', 1)"
    )
    batches = f"INSERT INTO {db}.medicine_batches"
    with pytest.raises(DatabaseError, match="Check constraint"):
        root.exec_driver_sql(
            f"{batches} (medicine_id, batch_number, manufacturing_date, expiry_date)"
            " VALUES (1, 'B1', '2028-01-01', '2026-01-01')"
        )
    with pytest.raises(IntegrityError, match="foreign key"):
        root.exec_driver_sql(f"{batches} (medicine_id, batch_number) VALUES (999, 'B1')")
    with pytest.raises(DatabaseError, match="role"):
        root.exec_driver_sql(
            f"INSERT INTO {db}.users (full_name, email, password_hash, role)"
            " VALUES ('x', 'x@test.example', 'x', 'SUPERUSER')"
        )


def test_old_rows_survive_the_change_on_mysql(root, databases, alembic_config):
    from test_migrations import add_old_rows, check_nothing_was_lost

    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "0001")
    engine = build_engine(_url("root", "MYSQL_ROOT_PASSWORD", databases["by_alembic"]))
    with engine.connect() as connection:
        add_old_rows(connection)
    command.upgrade(alembic_config, "head")
    with engine.connect() as connection:
        check_nothing_was_lost(connection)
    # And back again, which is possible as long as every check has an account.
    command.downgrade(alembic_config, "0001")
    with engine.connect() as connection:
        names = connection.execute(text("SELECT manufacturer FROM medicines ORDER BY medicine_id"))
        assert list(names.scalars()) == ["SAMPLE Labs", "SAMPLE Labs", "SAMPLE Care"]
    engine.dispose()
    command.downgrade(alembic_config, "base")


def test_old_checks_are_cleared_and_counted_on_mysql(databases, alembic_config, tmp_path):
    from app.config import Settings
    from app.models import FlaggedReport, ReviewStatus, Role, User
    from app.services.retention import clear_old_checks
    from app.services.statistics import admin_statistics, verification_statistics
    from sqlalchemy.orm import Session
    from test_retention import NOW, add_check

    command.upgrade(alembic_config, "head")
    engine = build_engine(_url("root", "MYSQL_ROOT_PASSWORD", databases["by_alembic"]))
    settings = Settings(_env_file=None, jwt_secret="x" * 32, storage_dir=tmp_path)
    with Session(engine) as db:
        user = User(full_name="x", email="r@test.example", password_hash="x", role=Role.CONSUMER)
        db.add(user)
        db.flush()
        for days_old, name in ((200, "old"), (200, "reported"), (5, "new")):
            check = add_check(db, settings, user.user_id, days_old, name)
            if name == "reported":
                db.add(
                    FlaggedReport(
                        verification_id=check.verification_id,
                        reported_by=user.user_id,
                        reporter_role=user.role,
                        report_reason="Looks odd",
                        review_status=ReviewStatus.PENDING,
                    )
                )
        db.commit()
        assert clear_old_checks(db, settings, NOW) == 1
        assert sorted(p.name for p in tmp_path.iterdir()) == ["new.jpg", "reported.jpg"]

        check.verification_date = datetime.now(UTC).replace(tzinfo=None)
        db.commit()
        numbers = verification_statistics(db, 30, user)
        assert (numbers["total"], numbers["daily"][-1]["SUSPICIOUS"]) == (1, 1)
        assert numbers["top_suspicious"] == [{"medicine_name": "Samplomol 500", "count": 1}]
        assert numbers["conflicts"]["expiry_date"] == 1
        assert admin_statistics(db, 30, user)
    engine.dispose()


def test_migration_can_be_undone(root, databases, alembic_config):
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    assert not root.exec_driver_sql(f"SHOW TABLES FROM {databases['by_alembic']}").all()


def test_the_api_account_cannot_change_the_schema():
    engine = build_engine(_url("mediguard_app", "MYSQL_APP_PASSWORD", "mediguard_db"))
    with engine.connect() as connection:
        grants = list(connection.exec_driver_sql("SHOW GRANTS").scalars())
    engine.dispose()
    assert grants == [
        "GRANT USAGE ON *.* TO `mediguard_app`@`%`",
        "GRANT SELECT, INSERT, UPDATE, DELETE ON `mediguard_db`.* TO `mediguard_app`@`%`",
    ]
