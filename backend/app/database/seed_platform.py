"""Loads the reference files of the platform: sources, products, prices, medicine information and
rare-disease medicines. Part of `python -m app.database.seed`.

Each file is loaded once. Afterwards the records belong to the admins, who can change or import
them, so a restart never puts back what they changed. To load a file again, import it on the
website: that updates the records and adds what is missing.
"""

import csv
import logging
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_DIR
from app.models import (
    DataSource,
    DataSyncLog,
    Manufacturer,
    Medicine,
    PriceRecord,
    PriceType,
    SyncStatus,
)
from app.services.catalogue import derive_ingredients
from app.services.importing import import_rows, replace_price

logger = logging.getLogger("mediguard.seed")
REFERENCE = REPO_DIR / "datasets"
DEMO = REPO_DIR / "database" / "demo"
SAMPLE_SOURCE = "SAMPLE"
# Dataset and file, in an order where each one finds what it needs.
REFERENCE_FILES = (
    ("medicines", "medicine_reference/indian_products.csv"),
    ("ceiling_prices", "medicine_prices/ceiling_prices.csv"),
    ("rare_medicines", "rare_medicines/rare_medicines.csv"),
    ("rare_country_status", "rare_medicines/rare_country_status.csv"),
    ("rare_availability", "rare_medicines/rare_availability.csv"),
    ("clinical_trials", "rare_medicines/clinical_trials.csv"),
    ("official_sites", "rare_medicines/official_sites.csv"),
    ("medicine_information", "medicine_reference/medicine_information.csv"),
)


def _rows(path) -> Iterator[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        yield from csv.DictReader(file)


def _loaded(db: Session, name: str) -> bool:
    return bool(db.scalar(select(DataSyncLog.sync_id).where(DataSyncLog.file_name == name)))


def seed_sources(db: Session) -> int:
    known = set(db.scalars(select(DataSource.code)))
    new = [
        DataSource(
            **{name: value or None for name, value in row.items() if name != "is_demo"},
            is_demo=row["is_demo"] == "1",
        )
        for row in _rows(REFERENCE / "medicine_reference" / "data_sources.csv")
        if row["code"] not in known
    ]
    db.add_all(new)
    db.flush()
    return len(new)


def seed_reference_files(db: Session) -> int:
    """The files with official data. They are also loaded in production."""
    added = 0
    for dataset, path in REFERENCE_FILES:
        name = path.split("/")[-1]  # as in the import log
        if _loaded(db, name):
            continue
        rows = _rows(REFERENCE / path)
        if dataset == "medicines":  # the name of its price column in the file is the same
            rows = ({**row, "last_verified": row["effective_date"]} for row in rows)
        result = import_rows(db, dataset, rows, file_name=name)
        for problem in result.problems:
            logger.warning("%s: %s", name, problem)
        added += result.added
    return added


def complete_older_records(db: Session) -> int:
    """Gives the medicines from before the platform their ingredients and, for the invented ones,
    the source SAMPLE. Runs on every start and only touches what is still empty."""
    sample = db.scalar(select(DataSource).where(DataSource.code == SAMPLE_SOURCE))
    changed = 0
    query = select(Medicine).join(Medicine.maker).where(~Medicine.ingredients.any())
    for medicine in db.scalars(query).all():
        if medicine.source_id is None and medicine.maker.name.startswith("SAMPLE "):
            medicine.source_id = sample.source_id
        if medicine.generic_name:
            derive_ingredients(db, medicine)
            changed += 1
    return changed


def seed_demo_products(db: Session) -> int:
    """Codes and invented prices for the sample medicines, all marked as demonstration."""
    name = "sample_products.csv"
    if _loaded(db, name):
        return 0
    sample = db.scalar(select(DataSource).where(DataSource.code == SAMPLE_SOURCE))
    codes = []
    for row in _rows(DEMO / name):
        medicine = db.scalar(
            select(Medicine)
            .join(Medicine.maker)
            .where(
                Medicine.medicine_name == row["medicine_name"],
                Manufacturer.name.startswith("SAMPLE "),
            )
        )
        if medicine is None:  # an admin deleted or renamed it
            continue
        for field in ("brand_name", "route", "release_type", "therapeutic_category"):
            setattr(medicine, field, getattr(medicine, field) or row[field])
        derive_ingredients(db, medicine)
        replace_price(
            db,
            PriceRecord(
                price_type=PriceType.MRP,
                medicine_id=medicine.medicine_id,
                amount=row["mrp"],
                pack_size=row["pack_size"],
                units_per_pack=row["units_per_pack"],
                unit_name=row["unit_name"],
                source_id=sample.source_id,
                source_reference="Invented price for demonstration",
            ),
        )
        codes.append(
            {
                "medicine_name": row["medicine_name"],
                "manufacturer": medicine.maker.name,
                "gtin": row["gtin"],
                "note": "Demonstration code of the product",
            }
        )
    for row in _rows(DEMO / "sample_codes.csv"):
        owner = next((c for c in codes if c["medicine_name"] == row["medicine_name"]), None)
        if owner:
            codes.append({**row, "manufacturer": owner["manufacturer"]})
    result = import_rows(db, "qr_codes", codes, sample, file_name="sample_codes.csv")
    for problem in result.problems:
        logger.warning("sample_codes.csv: %s", problem)
    db.add(
        DataSyncLog(
            source_id=sample.source_id,
            dataset="medicines",
            file_name=name,
            status=SyncStatus.COMPLETED,
            rows_updated=len([c for c in codes if "code_text" not in c]),
        )
    )
    return result.added
