"""Puts rows from a CSV or Excel file into the medicine database.

Each dataset has a row model that says which columns there are and what may be in them. A row that
does not fit is left out and named in the import log; the others are saved. The same functions
load the reference files that come with MediGuard, so an import by an admin cannot do anything
else than those.
"""

import csv
import io
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ApprovalInCountry,
    AvailabilityRecord,
    ClinicalTrial,
    CountryStatus,
    DataSource,
    DataSyncLog,
    InformationBasis,
    MarketingStatus,
    Medicine,
    MedicineBatch,
    MedicineInformation,
    MedicineInteraction,
    MedicineQrCode,
    OrphanStatus,
    PriceRecord,
    PriceType,
    RareMedicine,
    SupplyStatus,
    SyncStatus,
    TrialStatus,
    User,
)
from app.services.catalogue import (
    find_or_add_ingredient,
    find_or_add_manufacturer,
    find_same,
    set_ingredients,
)
from app.services.codes import code_key, normal_gtin
from app.services.formulation import formulation_key, split_composition, usual_route
from app.services.parsing import normalize_batch

MAX_ROWS = 20_000
MAX_PROBLEMS = 100


def _day(value: Any) -> Any:
    """Excel gives a date with a time. Files also use 29/02/2028."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str) and "/" in value:
        try:
            return datetime.strptime(value.strip(), "%d/%m/%Y").date()
        except ValueError:
            return value
    return value


def _word(value: Any) -> Any:
    return value.strip().upper().replace(" ", "_") if isinstance(value, str) else value


def _text(length: int):
    return Annotated[str | None, Field(max_length=length)]


Day = Annotated[date | None, BeforeValidator(_day)]
Link = Annotated[str | None, Field(max_length=500, pattern=r"^https?://\S+$")]
Money = Annotated[Decimal | None, Field(gt=0, max_digits=10, decimal_places=2)]
Units = Annotated[Decimal | None, Field(gt=0, max_digits=8, decimal_places=2)]
Country = Annotated[str, BeforeValidator(_word), Field(pattern=r"^[A-Z]{2}$")]


class Row(BaseModel):
    model_config = ConfigDict(
        extra="ignore", str_strip_whitespace=True, coerce_numbers_to_str=True, frozen=True
    )

    source_code: _text(30) = None
    source_url: Link = None
    source_reference: _text(255) = None
    last_verified: Day = None


class MedicineRow(Row):
    """A medicine, and with `mrp` also its price."""

    medicine_name: Annotated[str, Field(min_length=1, max_length=150)]
    manufacturer: Annotated[str, Field(min_length=1, max_length=150)]
    brand_name: _text(150) = None
    generic_name: _text(150) = None
    ingredients: _text(1000) = Field(default=None, description="Paracetamol:500 mg;Caffeine:65 mg")
    dosage_form: _text(50) = None
    strength: _text(50) = None
    route: _text(50) = None
    release_type: _text(50) = None
    therapeutic_category: _text(150) = None
    country: _text(80) = None
    address: _text(300) = None
    mrp: Money = None
    pack_size: _text(50) = None
    units_per_pack: Units = None
    unit_name: _text(30) = None
    effective_date: Day = None
    valid_until: Day = None


class CeilingRow(Row):
    ingredients: Annotated[str, Field(min_length=1, max_length=1000)]
    dosage_form: Annotated[str, Field(min_length=1, max_length=50)]
    route: Annotated[str, Field(min_length=1, max_length=50)]
    release_type: Annotated[str, Field(min_length=1, max_length=50)]
    price: Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
    unit_name: _text(30) = None
    effective_date: Day = None
    valid_until: Day = None


class BatchRow(Row):
    medicine_name: Annotated[str, Field(min_length=1, max_length=150)]
    manufacturer: _text(150) = None
    batch_number: Annotated[str, Field(pattern=r"[A-Za-z0-9]", max_length=100)]
    manufacturing_date: Day = None
    expiry_date: Day = None
    reference_code: _text(150) = None


class CodeRow(Row):
    medicine_name: Annotated[str, Field(min_length=1, max_length=150)]
    manufacturer: _text(150) = None
    batch_number: _text(100) = None
    gtin: _text(20) = None
    serial_number: _text(50) = None
    code_text: _text(500) = None
    note: _text(255) = None


class InformationRow(Row):
    kind: Annotated[str, BeforeValidator(_word), Field(pattern=r"^(INGREDIENT|MEDICINE)$")]
    name: Annotated[str, Field(min_length=1, max_length=150)]
    basis: Annotated[InformationBasis, BeforeValidator(_word)]
    jurisdiction: _text(80) = None
    classification: _text(100) = None
    uses: _text(5000) = None
    mechanism: _text(5000) = None
    side_effects: _text(5000) = None
    precautions: _text(5000) = None
    contraindications: _text(5000) = None
    interactions: _text(5000) = None
    storage: _text(5000) = None
    source_updated: Day = None


class RareRow(Row):
    medicine_name: Annotated[str, Field(min_length=1, max_length=150)]
    generic_name: Annotated[str, Field(min_length=1, max_length=150)]
    manufacturer: Annotated[str, Field(min_length=1, max_length=150)]
    associated_diseases: Annotated[str, Field(min_length=1, max_length=2000)]
    other_brands: _text(255) = None
    dosage_form: _text(50) = None
    route: _text(50) = None
    strength: _text(255) = None
    therapeutic_category: _text(150) = None
    atc_code: _text(20) = None


class CountryRow(Row):
    generic_name: Annotated[str, Field(min_length=1, max_length=150)]
    country_code: Country
    country_name: Annotated[str, Field(min_length=1, max_length=80)]
    product_name: _text(255) = None
    manufacturer: _text(150) = None
    authorisation_holder: _text(150) = None
    regulator: _text(150) = None
    approval_status: Annotated[ApprovalInCountry, BeforeValidator(_word)]
    approval_date: Day = None
    authorisation_number: _text(100) = None
    approved_indication: _text(5000) = None
    orphan_status: Annotated[OrphanStatus, BeforeValidator(_word)] = OrphanStatus.STATUS_UNKNOWN
    orphan_date: Day = None
    orphan_designation: _text(2000) = None
    orphan_url: Link = None
    marketing_status: Annotated[MarketingStatus, BeforeValidator(_word)] = (
        MarketingStatus.STATUS_UNKNOWN
    )
    official_url: Link = None
    remarks: _text(500) = None


class SupplyRow(Row):
    generic_name: Annotated[str, Field(min_length=1, max_length=150)]
    country_code: Country
    supply_status: Annotated[SupplyStatus, BeforeValidator(_word)]
    distributor: _text(255) = None
    distribution_notes: _text(500) = None
    procurement: _text(500) = None
    patient_support_url: Link = None


class TrialRow(Row):
    generic_name: Annotated[str, Field(min_length=1, max_length=150)]
    trial_number: Annotated[str, Field(min_length=1, max_length=50)]
    title: Annotated[str, Field(min_length=1, max_length=500)]
    trial_status: Annotated[TrialStatus, BeforeValidator(_word)]
    phase: _text(50) = None
    conditions: _text(500) = None
    sponsor: _text(255) = None
    countries: _text(1000) = Field(default=None, description="India; United States")
    registry_updated: Day = None


class SiteRow(Row):
    generic_name: Annotated[str, Field(min_length=1, max_length=150)]
    official_site: Annotated[str, Field(max_length=500, pattern=r"^https?://\S+$")]


# --- What to do with a row. Each returns True for a new record, False for a changed one. ---


def _ingredients(text: str | None, generic: str | None, strength: str | None):
    if not text:
        return split_composition(generic, strength)
    pairs = (part.partition(":") for part in text.split(";") if part.strip())
    return [(name.strip(), amount.strip() or None) for name, _, amount in pairs]


def _apply(record: Any, row: Row, names: str) -> None:
    """An empty cell leaves what is there. Somebody may have filled it in by hand."""
    for name in names.split():
        value = getattr(row, name)
        if value is not None:
            setattr(record, name, value)


def _source(record: Any, row: Row, source: DataSource) -> None:
    record.source_id = source.source_id
    for name in ("source_url", "source_reference", "last_verified"):
        if hasattr(record, name):
            value = getattr(row, name)
            setattr(record, name, value if value is not None or name != "last_verified" else _now())


def _now() -> date:
    return datetime.now(UTC).date()


def _add_medicine(db: Session, row: MedicineRow, source: DataSource) -> bool:
    maker = find_or_add_manufacturer(db, row.manufacturer, row.country, row.address)
    medicine = find_same(
        db, row.medicine_name, maker.manufacturer_id, row.strength, row.dosage_form
    )
    new = medicine is None
    if medicine is None:
        medicine = Medicine(medicine_name=row.medicine_name, maker=maker)
        db.add(medicine)
    _apply(
        medicine,
        row,
        "brand_name generic_name dosage_form strength route release_type therapeutic_category",
    )
    medicine.route = medicine.route or usual_route(medicine.dosage_form)
    if new or medicine.source_id == source.source_id:
        _source(medicine, row, source)
    db.flush()
    set_ingredients(db, medicine, _ingredients(row.ingredients, row.generic_name, row.strength))
    if row.mrp:
        _add_price(db, row, source, medicine)
    return new


def _add_price(db: Session, row: MedicineRow, source: DataSource, medicine: Medicine) -> None:
    replace_price(
        db,
        PriceRecord(
            price_type=PriceType.MRP,
            medicine_id=medicine.medicine_id,
            amount=row.mrp,
            pack_size=row.pack_size,
            units_per_pack=row.units_per_pack,
            unit_name=row.unit_name,
            source_id=source.source_id,
            source_url=row.source_url,
            source_reference=row.source_reference,
            effective_date=row.effective_date,
            valid_until=row.valid_until,
            last_verified=row.last_verified or _now(),
        ),
    )


def replace_price(db: Session, price: PriceRecord) -> bool:
    """The new price is the current one, and the one before it stays as history. The same price
    again only counts as checked. Returns whether it is a new one."""
    same_thing = (
        PriceRecord.medicine_id == price.medicine_id
        if price.price_type is PriceType.MRP
        else PriceRecord.formulation_key == price.formulation_key
    )
    query = select(PriceRecord).where(
        same_thing,
        PriceRecord.price_type == price.price_type,
        PriceRecord.source_id == price.source_id,
        PriceRecord.is_current.is_(True),
    )
    for old in db.scalars(query):
        if (old.amount, old.pack_size, old.effective_date) == (
            price.amount,
            price.pack_size,
            price.effective_date,
        ):
            old.last_verified = price.last_verified
            return False
        old.is_current = False
    db.add(price)
    return True


def _add_ceiling(db: Session, row: CeilingRow, source: DataSource) -> bool:
    key = formulation_key(
        _ingredients(row.ingredients, None, None), row.dosage_form, row.route, row.release_type
    )
    if key is None:
        raise ValueError("The strength of an ingredient is missing or cannot be understood.")
    return replace_price(
        db,
        PriceRecord(
            price_type=PriceType.CEILING_PRICE,
            formulation_key=key,
            amount=row.price,
            unit_name=row.unit_name,
            source_id=source.source_id,
            source_url=row.source_url,
            source_reference=row.source_reference,
            effective_date=row.effective_date,
            valid_until=row.valid_until,
            last_verified=row.last_verified or _now(),
        ),
    )


def _find_medicine(db: Session, name: str, manufacturer: str | None) -> Medicine:
    query = select(Medicine).where(Medicine.medicine_name == name)
    if manufacturer:
        query = query.where(Medicine.maker.has(name=manufacturer))
    found = db.scalars(query.limit(2)).all()
    if not found:
        raise ValueError(f"There is no medicine called {name} in the records.")
    if len(found) > 1:
        raise ValueError(f"There are several medicines called {name}. Add the manufacturer.")
    return found[0]


def _find_batch(db: Session, medicine: Medicine, number: str) -> MedicineBatch | None:
    query = select(MedicineBatch).where(MedicineBatch.medicine_id == medicine.medicine_id)
    wanted = normalize_batch(number)
    return next((b for b in db.scalars(query) if normalize_batch(b.batch_number) == wanted), None)


def _add_batch(db: Session, row: BatchRow, _source_: DataSource) -> bool:
    made, expires = row.manufacturing_date, row.expiry_date
    if made and expires and expires < made:
        raise ValueError("The expiry date is before the manufacturing date.")
    medicine = _find_medicine(db, row.medicine_name, row.manufacturer)
    batch = _find_batch(db, medicine, row.batch_number)
    new = batch is None
    if batch is None:
        batch = MedicineBatch(medicine_id=medicine.medicine_id, batch_number=row.batch_number)
        db.add(batch)
    _apply(batch, row, "manufacturing_date expiry_date reference_code")
    return new


def _add_code(db: Session, row: CodeRow, _source_: DataSource) -> bool:
    medicine = _find_medicine(db, row.medicine_name, row.manufacturer)
    batch = _find_batch(db, medicine, row.batch_number) if row.batch_number else None
    if row.batch_number and batch is None:
        raise ValueError(f"{row.medicine_name} has no batch {row.batch_number}.")
    gtin = normal_gtin(row.gtin) if row.gtin else None
    if row.gtin and gtin is None:
        raise ValueError("The product number (GTIN) has a wrong length or check digit.")
    if not gtin and not row.code_text:
        raise ValueError("A product number (GTIN) or the text of the code is needed.")
    key = code_key(gtin, batch.batch_number if batch else None, row.serial_number, row.code_text)
    code = db.scalar(select(MedicineQrCode).where(MedicineQrCode.code_key == key))
    new = code is None
    if code is None:
        code = MedicineQrCode(code_key=key)
        db.add(code)
    code.medicine_id = medicine.medicine_id
    code.batch_id = batch.batch_id if batch else None
    code.gtin, code.serial_number, code.code_text = gtin, row.serial_number, row.code_text
    code.note = row.note or code.note
    return new


def _add_information(db: Session, row: InformationRow, source: DataSource) -> bool:
    if row.kind == "INGREDIENT":
        owner = {"ingredient_id": find_or_add_ingredient(db, row.name).ingredient_id}
    else:
        owner = {"medicine_id": _find_by_generic(db, row.name).medicine_id}
    information = db.scalar(
        select(MedicineInformation).filter_by(
            **owner, source_id=source.source_id, jurisdiction=row.jurisdiction, basis=row.basis
        )
    )
    new = information is None
    if information is None:
        information = MedicineInformation(
            **owner, basis=row.basis, jurisdiction=row.jurisdiction, source_id=source.source_id
        )
        db.add(information)
    _apply(
        information,
        row,
        "classification uses mechanism side_effects precautions contraindications storage"
        " source_updated",
    )
    _source(information, row, source)
    if row.interactions:
        information.interactions = [MedicineInteraction(description=row.interactions)]
    return new


def _find_by_generic(db: Session, name: str) -> Medicine:
    """A rare-disease medicine, which the files name by its active ingredient."""
    query = (
        select(Medicine)
        .join(RareMedicine, RareMedicine.medicine_id == Medicine.medicine_id)
        .where(Medicine.generic_name == name)
    )
    medicine = db.scalar(query.order_by(Medicine.medicine_id).limit(1))
    if medicine is None:
        raise ValueError(f"There is no rare-disease medicine with the generic name {name}.")
    return medicine


def _add_rare(db: Session, row: RareRow, source: DataSource) -> bool:
    maker = find_or_add_manufacturer(db, row.manufacturer)
    query = (
        select(RareMedicine)
        .join(RareMedicine.medicine)
        .where(Medicine.medicine_name == row.medicine_name)
    )
    rare = db.scalar(query.limit(1))
    new = rare is None
    if rare is None:
        medicine = Medicine(medicine_name=row.medicine_name, maker=maker)
        db.add(medicine)
        db.flush()
        rare = RareMedicine(medicine_id=medicine.medicine_id)
        db.add(rare)
    else:
        medicine = rare.medicine
    strength = row.strength or ""
    medicine.brand_name = row.medicine_name
    medicine.generic_name = row.generic_name
    medicine.maker = maker
    _apply(medicine, row, "dosage_form route therapeutic_category")
    # Several strengths do not fit in the field. Each has its own line in the source.
    medicine.strength = strength if len(strength) <= 50 else f"{strength[:46].rsplit(';', 1)[0]}; …"
    _source(medicine, row, source)
    rare.associated_diseases = row.associated_diseases
    _apply(rare, row, "other_brands atc_code")
    _source(rare, row, source)
    db.flush()
    names = [name for name, _ in split_composition(row.generic_name, None)]
    set_ingredients(db, medicine, [(name, None) for name in names])
    return new


def _add_country(db: Session, row: CountryRow, source: DataSource) -> bool:
    medicine = _find_by_generic(db, row.generic_name)
    status = db.scalar(
        select(CountryStatus).filter_by(
            medicine_id=medicine.medicine_id, country_code=row.country_code
        )
    )
    new = status is None
    if status is None:
        status = CountryStatus(medicine_id=medicine.medicine_id)
        db.add(status)
    # Here an empty cell does clear the field: an approval that ended must not leave its date.
    for name in CountryRow.model_fields:
        if name in CountryStatus.__table__.columns:
            setattr(status, name, getattr(row, name))
    status.source_id = source.source_id
    status.last_verified = row.last_verified or _now()
    return new


def _add_supply(db: Session, row: SupplyRow, source: DataSource) -> bool:
    medicine = _find_by_generic(db, row.generic_name)
    record = db.scalar(
        select(AvailabilityRecord).filter_by(
            medicine_id=medicine.medicine_id, country_code=row.country_code
        )
    )
    new = record is None
    if record is None:
        record = AvailabilityRecord(medicine_id=medicine.medicine_id)
        db.add(record)
    for name in SupplyRow.model_fields:
        if name in AvailabilityRecord.__table__.columns:
            setattr(record, name, getattr(row, name))
    _source(record, row, source)
    return new


def _add_trial(db: Session, row: TrialRow, source: DataSource) -> bool:
    medicine = _find_by_generic(db, row.generic_name)
    trial = db.scalar(
        select(ClinicalTrial).filter_by(
            medicine_id=medicine.medicine_id, trial_number=row.trial_number
        )
    )
    new = trial is None
    if trial is None:
        trial = ClinicalTrial(medicine_id=medicine.medicine_id)
        db.add(trial)
    for name in TrialRow.model_fields:
        if name in ClinicalTrial.__table__.columns:
            setattr(trial, name, getattr(row, name))
    _source(trial, row, source)
    return new


def _add_site(db: Session, row: SiteRow, _source: DataSource) -> bool:
    """Only the link. The source of the medicine itself stays."""
    medicine = _find_by_generic(db, row.generic_name)
    rare = db.scalar(select(RareMedicine).filter_by(medicine_id=medicine.medicine_id))
    rare.official_site = row.official_site
    return False


@dataclass(frozen=True)
class Dataset:
    title: str
    model: type[Row]
    save: Callable[[Session, Any, DataSource], bool]


DATASETS = {
    "medicines": Dataset("Medicines, with prices if you have them", MedicineRow, _add_medicine),
    "batches": Dataset("Batches", BatchRow, _add_batch),
    "ceiling_prices": Dataset("Ceiling prices", CeilingRow, _add_ceiling),
    "qr_codes": Dataset("QR codes", CodeRow, _add_code),
    "medicine_information": Dataset("Medicine information", InformationRow, _add_information),
    "rare_medicines": Dataset("Rare-disease medicines", RareRow, _add_rare),
    "rare_country_status": Dataset("Rare: status by country", CountryRow, _add_country),
    "rare_availability": Dataset("Rare: supply by country", SupplyRow, _add_supply),
    "clinical_trials": Dataset("Rare: clinical trials", TrialRow, _add_trial),
    "official_sites": Dataset("Rare: websites of manufacturers", SiteRow, _add_site),
}


@dataclass
class ImportResult:
    added: int = 0
    updated: int = 0
    rejected: int = 0
    problems: list[str] = field(default_factory=list)

    @property
    def status(self) -> SyncStatus:
        if not self.rejected:
            return SyncStatus.COMPLETED
        return SyncStatus.PARTIAL if self.added or self.updated else SyncStatus.FAILED


def import_rows(
    db: Session,
    dataset: str,
    rows: Iterable[dict[str, Any]],
    default_source: DataSource | None = None,
    *,
    user: User | None = None,
    file_name: str | None = None,
) -> ImportResult:
    """Saves what fits and logs the import. The caller commits."""
    kind = DATASETS[dataset]
    result = ImportResult()
    sources = {source.code: source for source in db.scalars(select(DataSource))}
    used: set[int] = set()
    for number, cells in enumerate(rows, start=2):  # the first row has the column names
        try:
            if number > MAX_ROWS + 1:
                raise ValueError(f"Only the first {MAX_ROWS:,} rows are read.")
            row = kind.model.model_validate(_filled(cells))
            source = sources.get(row.source_code) if row.source_code else default_source
            if source is None:
                raise ValueError(f"The source {row.source_code or ''} is not known.")
            if kind.save(db, row, source):
                result.added += 1
            else:
                result.updated += 1
            used.add(source.source_id)
            db.flush()
        except (ValidationError, ValueError) as problem:
            result.rejected += 1
            if len(result.problems) < MAX_PROBLEMS:
                result.problems.append(f"Row {number}: {_said(problem)}")
            if number > MAX_ROWS + 1:
                break
    for source in sources.values():
        if source.source_id in used:
            source.last_synced_at = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    only = used.pop() if len(used) == 1 else None
    db.add(
        DataSyncLog(
            source_id=only or (default_source.source_id if default_source else None),
            dataset=dataset,
            file_name=file_name,
            imported_by=user.user_id if user else None,
            status=result.status,
            rows_added=result.added,
            rows_updated=result.updated,
            rows_rejected=result.rejected,
            problems=result.problems or None,
        )
    )
    return result


def _filled(cells: dict[str, Any]) -> dict[str, Any]:
    """Without empty cells. Column names may be written as "Medicine Name"."""
    return {
        str(name).strip().lower().replace(" ", "_"): value
        for name, value in cells.items()
        if name and value is not None and str(value).strip()
    }


def _said(problem: Exception) -> str:
    if not isinstance(problem, ValidationError):
        return str(problem)
    first = problem.errors()[0]
    where = str(first["loc"][0]) if first["loc"] else "row"
    if first["type"] == "missing":
        return f"{where} is empty."
    return f"{where}: {first['msg']}."


def read_table(name: str, content: bytes) -> Iterator[dict[str, Any]]:
    """The rows of a CSV or Excel file, by column name."""
    import pandas as pd

    if name.lower().endswith(".xlsx"):
        table = pd.read_excel(io.BytesIO(content), dtype=object, engine="openpyxl")
        yield from table.where(table.notna(), None).to_dict("records")
    elif name.lower().endswith(".csv"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("cp1252")  # what Excel saves on Windows
        yield from csv.DictReader(io.StringIO(text, newline=""))
    else:
        raise ValueError("Only .csv and .xlsx files can be imported.")
