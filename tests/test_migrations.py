"""The change from six to nine tables keeps every row. Here on SQLite, also on MySQL."""

import pytest
from alembic import command
from alembic.config import Config
from app.config import BACKEND_DIR, get_settings
from app.database.connection import build_engine
from app.database.models import Base
from sqlalchemy import inspect, make_url, text
from sqlalchemy.exc import IntegrityError

# As the six-table version wrote them.
OLD_ROWS = """
INSERT INTO users (user_id, full_name, email, password_hash, role)
  VALUES (1, 'Ann', 'ann@test.example', 'x', 'CONSUMER'), (2, 'Bo', 'bo@test.example', 'x', 'PHARMACIST');
INSERT INTO medicines (medicine_id, medicine_name, manufacturer)
  VALUES (1, 'Samplomol 500', 'SAMPLE Labs'), (2, 'Demoxil 250', 'SAMPLE Labs '), (3, 'Testifen', 'SAMPLE Care');
INSERT INTO medicine_batches (batch_id, medicine_id, batch_number, expiry_date)
  VALUES (7, 1, 'SMP2401A', '2028-02-29');
INSERT INTO verifications (verification_id, user_id, batch_id, image_path, verification_status)
  VALUES (11, 1, 7, 'a.jpg', 'SUSPICIOUS'), (12, 2, NULL, 'b.jpg', 'UNABLE_TO_VERIFY');
INSERT INTO verification_details (detail_id, verification_id, ocr_batch_number, yolo_detected, cnn_score, ai_analysis)
  VALUES (21, 11, 'SMP2401A', 1, 0.2500, '{"explanation": "old"}'), (22, 12, NULL, 0, NULL, '{}');
INSERT INTO flagged_reports (report_id, verification_id, reported_by, reviewed_by, report_reason, review_status)
  VALUES (31, 11, 2, NULL, 'Looks odd', 'UNDER_REVIEW')
"""  # noqa: E501


def add_old_rows(connection) -> None:
    for statement in OLD_ROWS.split(";"):
        connection.execute(text(statement))
    connection.commit()


def check_nothing_was_lost(connection) -> None:
    def rows(query: str) -> list[tuple]:
        return [tuple(row) for row in connection.execute(text(query))]

    assert rows(
        "SELECT medicine_id, name FROM medicines JOIN manufacturers USING (manufacturer_id)"
        " ORDER BY medicine_id"
    ) == [(1, "SAMPLE Labs"), (2, "SAMPLE Labs"), (3, "SAMPLE Care")]
    assert rows(
        "SELECT verification_id, user_id, actor_role, batch_id, image_path, verification_status"
        " FROM verifications ORDER BY verification_id"
    ) == [
        (11, 1, "CONSUMER", 7, "a.jpg", "SUSPICIOUS"),
        (12, 2, "HEALTHCARE_PROFESSIONAL", None, "b.jpg", "UNABLE_TO_VERIFY"),
    ]
    assert rows(
        "SELECT detail_id, ocr_batch_number, ai_analysis, quality_score, fields_edited_by_user"
        " FROM verification_details ORDER BY detail_id"
    ) == [(21, "SMP2401A", '{"explanation": "old"}', None, None), (22, None, "{}", None, None)]
    assert rows("SELECT cnn_score FROM verification_details WHERE detail_id = 21")[0][0] == 0.25
    assert rows(
        "SELECT report_id, reported_by, reporter_role, report_reason, review_status"
        " FROM flagged_reports"
    ) == [(31, 2, "HEALTHCARE_PROFESSIONAL", "Looks odd", "UNDER_REVIEW")]
    assert rows("SELECT COUNT(*) FROM verifications WHERE verification_date IS NULL") == [(0,)]
    assert rows("SELECT DISTINCT is_active FROM users") == [(1,)]


@pytest.fixture
def sqlite_file(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{(tmp_path / 'app.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    yield build_engine(make_url(url)), Config(BACKEND_DIR / "alembic.ini")
    get_settings.cache_clear()


def test_old_rows_survive_the_change_on_sqlite(sqlite_file):
    engine, config = sqlite_file
    command.upgrade(config, "0001")
    with engine.connect() as connection:
        add_old_rows(connection)
    command.upgrade(config, "head")
    with engine.connect() as connection:
        check_nothing_was_lost(connection)
        connection.execute(
            text(
                "INSERT INTO verifications (actor_role, image_path, verification_status)"
                " VALUES ('CONSUMER', 'c.jpg', 'SUSPICIOUS')"
            )
        )
        for nameless in (
            "INSERT INTO verifications (actor_role, image_path, verification_status)"
            " VALUES ('ADMIN', 'c.jpg', 'SUSPICIOUS')",
            "INSERT INTO medicines (medicine_name, manufacturer_id) VALUES ('x', 99)",
            "INSERT INTO verification_findings (detail_id, kind, description)"
            " VALUES (21, 'OTHER', 'x')",
            "DELETE FROM manufacturers",
        ):
            with pytest.raises(IntegrityError):
                connection.execute(text(nameless))
    engine.dispose()


def test_a_new_sqlite_file_matches_the_models(sqlite_file):
    engine, config = sqlite_file
    command.upgrade(config, "head")
    command.check(config)  # raises if the models would need another migration
    assert set(inspect(engine).get_table_names()) == {*Base.metadata.tables, "alembic_version"}
    engine.dispose()
