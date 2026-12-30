"""What all tables share."""

import enum
from datetime import datetime

from sqlalchemy import TIMESTAMP, Enum, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def enum_column(python_enum: type[enum.Enum], name: str) -> Enum:
    """ENUM on MySQL; VARCHAR plus a CHECK on SQLite, so tests reject bad values too."""
    return Enum(python_enum, name=name, create_constraint=True)


def created() -> Mapped[datetime | None]:
    return mapped_column(TIMESTAMP, server_default=func.current_timestamp())


def changed() -> Mapped[datetime | None]:
    return mapped_column(
        TIMESTAMP, server_default=func.current_timestamp(), onupdate=func.current_timestamp()
    )
