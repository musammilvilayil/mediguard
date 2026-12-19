"""Engine and session handling."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings


def build_engine(url: URL) -> Engine:
    if url.get_backend_name() == "sqlite":
        return _build_sqlite_engine(url)
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={
            "connect_timeout": 5,
            "read_timeout": 30,
            "write_timeout": 30,
            # TIMESTAMP columns are then always read and written as UTC.
            "init_command": "SET time_zone = '+00:00'",
        },
    )


def _build_sqlite_engine(url: URL) -> Engine:
    """SQLite is for tests only. One shared connection keeps the in-memory data alive."""
    engine = create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _enforce_foreign_keys(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys = ON")

    return engine


@lru_cache
def get_engine() -> Engine:
    return build_engine(get_settings().app_db_url)


def get_db() -> Iterator[Session]:
    with sessionmaker(bind=get_engine(), expire_on_commit=False)() as session:
        yield session
