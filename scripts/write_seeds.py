"""Writes the seed files in database/ from the reference data: python scripts/write_seeds.py

The application loads its data itself when it starts (python -m app.database.seed). These files
hold the same records as plain SQL, for people who set up MySQL by hand: first schema.sql, then
seed_medicines.sql, seed_qr_data.sql, seed_price_data.sql and seed_rare_medicines.sql.
Accounts are not in them. tests/test_seed.py says when they have to be written again.
"""

import datetime
import decimal
import enum
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "backend"))

from app.database.seed import seed_photo_tests, seed_reference_data  # noqa: E402
from app.database.seed_platform import (  # noqa: E402
    complete_older_records,
    seed_demo_products,
    seed_reference_files,
    seed_sources,
)
from app.models import Base  # noqa: E402
from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

FOLDER = REPO / "database"
FILES = {
    "seed_medicines.sql": (
        "data_sources",
        "manufacturers",
        "active_ingredients",
        "medicines",
        "medicine_ingredients",
        "medicine_batches",
        "medicine_information",
        "medicine_interactions",
    ),
    "seed_qr_data.sql": ("medicine_qr_codes",),
    "seed_price_data.sql": ("medicine_price_records",),
    "seed_rare_medicines.sql": (
        "rare_disease_medicines",
        "medicine_country_status",
        "medicine_availability_records",
        "medicine_clinical_trials",
    ),
}
# When a row was written is left to the database.
MOMENTS = {"created_at", "updated_at", "imported_at", "last_synced_at"}
HEAD = """-- Written by scripts/write_seeds.py. Do not change it by hand.
-- Records of the source SAMPLE, manufacturers that start with SAMPLE and batches with a reference
-- code that starts with SAMPLE are DEMONSTRATION DATA. All others name their official source.
USE mediguard_db;
SET NAMES utf8mb4;
"""


def literal(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, enum.Enum):
        value = value.value
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, int | float | decimal.Decimal):
        return str(value)
    if isinstance(value, datetime.date):
        value = value.isoformat(" ") if isinstance(value, datetime.datetime) else value.isoformat()
    text = str(value).replace("\\", "\\\\").replace("'", "''").replace("\n", "\\n")
    return f"'{text}'"


def seeds() -> dict[str, str]:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed_sources(db)
        seed_reference_data(db)
        seed_photo_tests(db)
        seed_reference_files(db)
        complete_older_records(db)
        seed_demo_products(db)
        db.flush()
        return {name: HEAD + "".join(dump(db, t) for t in tables) for name, tables in FILES.items()}


def dump(db: Session, name: str) -> str:
    table = Base.metadata.tables[name]
    columns = [c for c in table.columns if c.name not in MOMENTS]
    rows = db.execute(select(*columns).order_by(*table.primary_key.columns)).all()
    lines = ",\n".join(f"({', '.join(map(literal, row))})" for row in rows)
    names = ", ".join(f"`{c.name}`" for c in columns)
    return f"\nINSERT INTO `{name}` ({names}) VALUES\n{lines};\n" if rows else ""


if __name__ == "__main__":
    for name, text in seeds().items():
        (FOLDER / name).write_text(text, encoding="utf-8", newline="\n")
        print(name, text.count("\n"), "lines")
