"""Writes database/schema.sql from the models: python scripts/write_schema.py

The application itself creates its tables with Alembic. This file is for people who want to read
the schema or run it by hand. tests/test_models.py says when it has to be written again.
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "backend"))

from app.database.models import Base  # noqa: E402
from sqlalchemy.dialects import mysql  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

TARGET = REPO / "database" / "schema.sql"
HEAD = """-- The MediGuard tables as plain SQL, for MySQL 8. Written by scripts/write_schema.py.
-- The application creates them with Alembic (backend/alembic), which gives the same result.

CREATE DATABASE IF NOT EXISTS mediguard_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE mediguard_db;
"""


def schema() -> str:
    dialect = mysql.dialect()
    parts = [HEAD]
    for table in Base.metadata.sorted_tables:
        text = str(CreateTable(table).compile(dialect=dialect)).strip().replace("\t", "  ")
        text = re.sub(r"[ ]+\n", "\n", text)
        parts.append(f"{text} ENGINE=InnoDB;\n")
        parts += [
            f"{CreateIndex(index).compile(dialect=dialect)};\n"
            for index in sorted(table.indexes, key=lambda index: index.name)
        ]
    return "\n".join(parts)


if __name__ == "__main__":
    TARGET.write_text(schema(), encoding="utf-8", newline="\n")
    print(TARGET)
