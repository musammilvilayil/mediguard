import os

# Set before app.config is imported, so tests never read the developer's .env values.
os.environ.update(
    APP_ENV="test",
    DATABASE_URL="sqlite+pysqlite:///:memory:",
    JWT_SECRET="test-only-secret-that-is-long-enough-0123456789",
)

import pytest
from app.config import Settings, get_settings
from app.database.connection import get_engine
from app.database.models import Base
from app.database.seed import seed
from app.main import create_app
from app.services import external, ocr, verification
from fastapi.testclient import TestClient

# Nor anything else from the developer's files, such as a Gemini key.
Settings.model_config["env_file"] = None


@pytest.fixture(autouse=True)
def _fresh_state(tmp_path, monkeypatch):
    """Every test gets its own empty database and upload folder, and no models."""
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "uploads"))
    # No test may load a real model. The text reader sees a blank package unless told otherwise.
    for name in ("YOLO_WEIGHTS", "YOLO_GENERIC_WEIGHTS", "CNN_WEIGHTS"):
        monkeypatch.setenv(name, str(tmp_path / f"no-{name.lower()}.pt"))
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", lambda _pixels: [])
    get_settings.cache_clear()
    get_engine.cache_clear()
    verification.forget_readings()
    external._known.clear()
    Base.metadata.create_all(get_engine())
    yield
    get_engine().dispose()


_seeded: list[bytes] = []


@pytest.fixture
def reference_data():
    """All records that MediGuard comes with. Loading them takes seconds, so it is done once and
    copied into the empty database of each test."""
    connection = get_engine().raw_connection().driver_connection
    if not _seeded:
        seed(get_engine())
        _seeded.append(connection.serialize())
    connection.deserialize(_seeded[0])
    connection.execute("PRAGMA foreign_keys = ON")


@pytest.fixture
def client():
    with TestClient(create_app(), raise_server_exceptions=False) as test_client:
        yield test_client
