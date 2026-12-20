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
    """A file, for START-MEDIGUARD.bat, or in memory for tests."""
    in_memory = not url.database or url.database == ":memory:"
    # In memory, every connection would see its own empty database, so one is shared.
    pool = {"poolclass": StaticPool} if in_memory else {}
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30}, **pool)

    @event.listens_for(engine, "connect")
    def _prepare(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys = ON")
        if not in_memory:
            connection.execute("PRAGMA journal_mode = WAL")  # reading goes on during a write

    return engine


@lru_cache
def get_engine() -> Engine:
    return build_engine(get_settings().app_db_url)


def get_db() -> Iterator[Session]:
    with sessionmaker(bind=get_engine(), expire_on_commit=False)() as session:
        yield session
