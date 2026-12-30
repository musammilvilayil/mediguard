"""The records behind the public pages, for admins. Mounted under /admin, which checks the role.

Every kind of record has the same four routes: list, add, change and delete. What differs is
described once per kind at the bottom of this file.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, create_model
from sqlalchemy import ColumnElement, Select, and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import CurrentUser
from app.config import get_settings
from app.database.connection import get_db
from app.errors import ApiError
from app.models import (
    ActiveIngredient,
    AvailabilityRecord,
    ClinicalTrial,
    CountryStatus,
    DataSource,
    Medicine,
    MedicineBatch,
    MedicineInformation,
    MedicineIngredient,
    MedicineInteraction,
    MedicineQrCode,
    PriceRecord,
    PriceType,
    QrScan,
    RareMedicine,
)
from app.schemas import records as shapes
from app.services.audit import Event, record
from app.services.catalogue import (
    derive_ingredients,
    find_or_add_ingredient,
    find_or_add_manufacturer,
)
from app.services.codes import as_element_string, code_key, normal_gtin
from app.services.formulation import ingredient_name
from app.services.importing import replace_price
from app.services.parsing import normalize_batch

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class Kind:
    path: str
    title: str  # for "There is no such …"
    model: type
    body: type[BaseModel]
    out: type[BaseModel]
    query: Callable[[], Select]
    searched: tuple[Any, ...]
    order: tuple[Any, ...]
    save: Callable[[Session, Any, Any], Any]  # (db, record or None, body) → record
    show: Callable[[Session, Any], dict]
    # Extra filters of the list: ?state=expired
    states: dict[str, Callable[[], ColumnElement[bool]]] = field(default_factory=dict)
    before_delete: Callable[[Session, Any], None] = lambda _db, _row: None


def mount(kind: Kind) -> None:
    listing = create_model(
        f"{kind.out.__name__}List", total=(int, ...), items=(list[kind.out], ...)
    )
    key = kind.model.__mapper__.primary_key[0]
    states = Literal[tuple(kind.states) or ("all",)]
    name = kind.path.replace("-", "_")

    def find(db: Session, number: int):
        row = db.scalar(kind.query().where(key == number))
        if row is None:
            raise ApiError(404, "record_not_found", f"There is no such {kind.title}.")
        return row

    def keep(db: Session, user, row, body, event: Event) -> dict:
        try:
            row = kind.save(db, row, body)
            db.flush()
        except IntegrityError:
            db.rollback()
            raise ApiError(409, "duplicate_record", f"This {kind.title} already exists.") from None
        number = getattr(row, key.key)
        record(db, user, event, kind=name, record_id=number)
        db.commit()
        db.expire_all()
        return kind.show(db, find(db, number))

    @router.get(f"/{kind.path}", response_model=listing, name=f"list_{name}")
    def list_records(
        db: Db,
        q: Annotated[str | None, Query(max_length=100)] = None,
        state: states | None = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> dict:
        query = kind.query()
        for word in (q or "").split()[:8]:
            query = query.where(or_(*(c.icontains(word, autoescape=True) for c in kind.searched)))
        if state in kind.states:
            query = query.where(kind.states[state]())
        total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
        rows = db.scalars(query.order_by(*kind.order).limit(limit).offset(offset)).unique().all()
        return {"total": total, "items": [kind.show(db, row) for row in rows]}

    @router.post(f"/{kind.path}", status_code=201, response_model=kind.out, name=f"add_{name}")
    def add_record(body: kind.body, user: CurrentUser, db: Db) -> dict:
        return keep(db, user, None, body, Event.RECORD_ADDED)

    @router.patch(f"/{kind.path}/{{number}}", response_model=kind.out, name=f"change_{name}")
    def change_record(number: int, body: kind.body, user: CurrentUser, db: Db) -> dict:
        return keep(db, user, find(db, number), body, Event.RECORD_CHANGED)

    @router.delete(f"/{kind.path}/{{number}}", status_code=204, name=f"delete_{name}")
    def delete_record(number: int, user: CurrentUser, db: Db) -> None:
        row = find(db, number)
        kind.before_delete(db, row)
        try:
            db.delete(row)
            db.flush()
        except IntegrityError:
            db.rollback()
            raise ApiError(409, "record_in_use", f"Other records use this {kind.title}.") from None
        record(db, user, Event.RECORD_DELETED, kind=name, record_id=number)
        db.commit()


# --- Shared by several kinds ------------------------------------------------------------


def _today() -> date:
    return datetime.now(UTC).date()


def _outdated(model) -> Callable[[], ColumnElement[bool]]:
    """Not compared with its source for a long time. Invented records have nothing to compare."""

    def condition() -> ColumnElement[bool]:
        limit = _today() - timedelta(days=get_settings().outdated_after_days)
        old = or_(model.last_verified.is_(None), model.last_verified < limit)
        return and_(old, model.source.has(DataSource.is_demo.is_(False)))

    return condition


def _need(db: Session, model: type, number: int, what: str):
    row = db.get(model, number)
    if row is None:
        raise ApiError(422, "invalid_input", f"Choose a {what} from the records.")
    return row


def _fill(row: Any, body: BaseModel, without: tuple[str, ...] = ()) -> None:
    for name, value in body.model_dump(exclude=set(without)).items():
        setattr(row, name, value)
    if hasattr(row, "last_verified"):
        row.last_verified = row.last_verified or _today()


def _columns(row: Any) -> dict:
    values = {column.key: getattr(row, column.key) for column in row.__mapper__.column_attrs}
    if "source_id" in values and getattr(row, "source", None):
        values["source_name"] = row.source.name
    return values


def _refuse(code: str, message: str) -> ApiError:
    return ApiError(409, code, message)


# --- Ingredients --------------------------------------------------------------------------


def _save_ingredient(db: Session, row: ActiveIngredient | None, body: shapes.IngredientRequest):
    plain = ingredient_name(body.name)
    same = db.scalar(select(ActiveIngredient).where(func.lower(ActiveIngredient.name) == plain))
    if same and same is not row:
        raise _refuse("duplicate_record", f"{same.name} is already in the list.")
    row = row or ActiveIngredient()
    row.name = " ".join(body.name.split())
    db.add(row)
    return row


def _show_ingredient(db: Session, row: ActiveIngredient) -> dict:
    count = select(func.count()).where(MedicineIngredient.ingredient_id == row.ingredient_id)
    text = select(MedicineInformation.information_id).where(
        MedicineInformation.ingredient_id == row.ingredient_id
    )
    return {
        **_columns(row),
        "medicine_count": db.scalar(count),
        "has_information": db.scalar(text.limit(1)) is not None,
    }


# --- Medicine information ---------------------------------------------------------------------


def _save_information(
    db: Session, row: MedicineInformation | None, body: shapes.InformationRequest
):
    _need(db, DataSource, body.source_id, "source")
    row = row or MedicineInformation()
    _fill(row, body, ("ingredient_name", "interactions"))
    row.ingredient_id = None
    if body.ingredient_name:
        row.ingredient_id = find_or_add_ingredient(db, body.ingredient_name).ingredient_id
    else:
        _need(db, Medicine, body.medicine_id, "medicine")
    row.interactions = (
        [MedicineInteraction(description=body.interactions)] if body.interactions else []
    )
    db.add(row)
    return row


def _show_information(_db: Session, row: MedicineInformation) -> dict:
    return {
        **_columns(row),
        "about": row.ingredient.name if row.ingredient else row.medicine.medicine_name,
        "ingredient_name": row.ingredient.name if row.ingredient else None,
        "interactions": "\n\n".join(item.description for item in row.interactions) or None,
    }


# --- Prices -----------------------------------------------------------------------------------


def _save_price(db: Session, row: PriceRecord | None, body: shapes.PriceRequest):
    """A new price replaces the current one of the same source, which stays as history."""
    _need(db, DataSource, body.source_id, "source")
    price = row or PriceRecord(is_current=True)
    key = price.formulation_key
    _fill(price, body)
    if body.price_type is PriceType.MRP:
        _need(db, Medicine, body.medicine_id or 0, "medicine")
        price.formulation_key = None
    else:
        medicine = db.get(Medicine, body.medicine_id) if body.medicine_id else None
        if medicine and not medicine.formulation_key:
            raise ApiError(
                422,
                "invalid_input",
                f"The formulation of {medicine.medicine_name} is not complete: its ingredients, "
                "strengths, form, route and release type are needed.",
            )
        price.formulation_key = medicine.formulation_key if medicine else key
        price.medicine_id = None
        if price.formulation_key is None:
            raise ApiError(422, "invalid_input", "Choose a medicine of this formulation.")
    if row is None and not replace_price(db, price):
        raise _refuse("duplicate_record", "The same price is already recorded.")
    return price


def _show_price(_db: Session, row: PriceRecord) -> dict:
    unit = row.unit_price
    return {
        **_columns(row),
        "subject": row.medicine.medicine_name if row.medicine else _readable(row.formulation_key),
        "manufacturer": row.medicine.manufacturer if row.medicine else None,
        "unit_price": round(unit, 2) if unit is not None else None,
        "expired": bool(row.valid_until and row.valid_until < _today()),
        "is_demo": row.source.is_demo,
    }


def _readable(key: str) -> str:
    """ "paracetamol=500000mcg|tablet|oral|conventional" as words."""
    amounts, form, route, release = key.split("|")
    parts = []
    for part in amounts.split("+"):
        name, _, strength = part.rpartition("=")
        number, per = [*strength.split("/"), ""][:2]
        if number.endswith("mcg") and float(number[:-3]) >= 1000:
            number = f"{float(number[:-3]) / 1000:g} mg"
        parts.append(f"{name} {number}{'/' + per if per else ''}")
    kind = "" if release == "conventional" else f", {release}"
    return f"{' + '.join(parts)}, {form}, {route}{kind}".capitalize()


# --- Codes ------------------------------------------------------------------------------------


def _save_code(db: Session, row: MedicineQrCode | None, body: shapes.CodeRequest):
    _need(db, Medicine, body.medicine_id, "medicine")
    batch = None
    if body.batch_number:
        wanted = normalize_batch(body.batch_number)
        query = select(MedicineBatch).where(MedicineBatch.medicine_id == body.medicine_id)
        batch = next((b for b in db.scalars(query) if normalize_batch(b.batch_number) == wanted), 0)
        if not batch:
            raise ApiError(422, "invalid_input", "This medicine has no batch with that number.")
    gtin = normal_gtin(body.gtin) if body.gtin else None
    if body.gtin and gtin is None:
        raise ApiError(
            422, "invalid_input", "The product number (GTIN) has a wrong length or check digit."
        )
    if not gtin and not body.code_text:
        raise ApiError(422, "invalid_input", "Fill in the product number or the text of the code.")
    row = row or MedicineQrCode()
    _fill(row, body, ("batch_number", "gtin"))
    row.gtin, row.batch_id = gtin, batch.batch_id if batch else None
    number = batch.batch_number if batch else None
    row.code_key = code_key(gtin, number, body.serial_number, body.code_text)
    db.add(row)
    return row


def _show_code(db: Session, row: MedicineQrCode) -> dict:
    batch = row.batch
    number, expiry = (batch.batch_number, batch.expiry_date) if batch else (None, None)
    return {
        **_columns(row),
        "medicine_name": row.medicine.medicine_name,
        "batch_number": number,
        "gs1_text": as_element_string(row.gtin, number, expiry, row.serial_number)
        if row.gtin
        else None,
        "scan_count": db.scalar(select(func.count()).where(QrScan.qr_id == row.qr_id)),
    }


# --- Rare-disease medicines -----------------------------------------------------------------------


def _save_rare(db: Session, row: RareMedicine | None, body: shapes.RareRequest):
    """Also writes the medicine itself, which the general search shows too."""
    _need(db, DataSource, body.source_id, "source")
    maker = find_or_add_manufacturer(db, body.manufacturer)
    known = db.scalar(
        select(RareMedicine)
        .join(RareMedicine.medicine)
        .where(func.lower(Medicine.medicine_name) == body.medicine_name.lower())
    )
    if known and known is not row:
        raise _refuse("duplicate_record", f"{body.medicine_name} is already in the list.")
    if row is None:
        medicine = Medicine(medicine_name=body.medicine_name, maker=maker)
        db.add(medicine)
        row = RareMedicine(medicine=medicine)
        db.add(row)
    medicine = row.medicine
    own = ("associated_diseases", "other_brands", "atc_code", "official_site", "is_listed")
    for name, value in body.model_dump(exclude={"manufacturer"}).items():
        if name in own or name in ("source_id", "source_url", "last_verified"):
            setattr(row, name, value)
        if name not in own:
            setattr(medicine, name, value)
    medicine.brand_name, medicine.maker = body.medicine_name, maker
    row.last_verified = medicine.last_verified = body.last_verified or _today()
    db.flush()
    derive_ingredients(db, medicine)
    return row


def _show_rare(_db: Session, row: RareMedicine) -> dict:
    medicine = row.medicine
    same = "medicine_name generic_name manufacturer dosage_form route strength therapeutic_category"
    return {**_columns(row), **{name: getattr(medicine, name) for name in same.split()}}


def _save_for_medicine(model: type) -> Callable:
    def save(db: Session, row: Any, body: BaseModel):
        _need(db, DataSource, body.source_id, "source")
        _need(db, Medicine, body.medicine_id, "medicine")
        row = row or model()
        _fill(row, body)
        db.add(row)
        return row

    return save


def _show_for_medicine(db: Session, row: Any) -> dict:
    return {**_columns(row), "medicine_name": db.get(Medicine, row.medicine_id).medicine_name}


# --- Sources -----------------------------------------------------------------------------------


def _save_source(db: Session, row: DataSource | None, body: shapes.SourceRequest):
    if row and row.is_demo and not body.is_demo:
        raise _refuse(
            "stays_demo", "Invented records cannot become real ones. Add a new source instead."
        )
    row = row or DataSource()
    _fill(row, body)
    db.add(row)
    return row


# --- The kinds ----------------------------------------------------------------------------------


def _expired() -> ColumnElement[bool]:
    return PriceRecord.valid_until < _today()


KINDS = (
    Kind(
        "ingredients",
        "ingredient",
        ActiveIngredient,
        shapes.IngredientRequest,
        shapes.IngredientRecord,
        lambda: select(ActiveIngredient),
        (ActiveIngredient.name,),
        (ActiveIngredient.name,),
        _save_ingredient,
        _show_ingredient,
    ),
    Kind(
        "medicine-information",
        "text",
        MedicineInformation,
        shapes.InformationRequest,
        shapes.InformationRecord,
        lambda: (
            select(MedicineInformation)
            .outerjoin(MedicineInformation.ingredient)
            .outerjoin(MedicineInformation.medicine)
        ),
        (ActiveIngredient.name, Medicine.medicine_name, Medicine.generic_name),
        (func.coalesce(ActiveIngredient.name, Medicine.medicine_name),),
        _save_information,
        _show_information,
        {"outdated": _outdated(MedicineInformation)},
    ),
    Kind(
        "prices",
        "price",
        PriceRecord,
        shapes.PriceRequest,
        shapes.PriceRow,
        lambda: (
            select(PriceRecord)
            .outerjoin(PriceRecord.medicine)
            .join(PriceRecord.source)
            .options(joinedload(PriceRecord.medicine).joinedload(Medicine.maker))
        ),
        (Medicine.medicine_name, Medicine.generic_name, PriceRecord.formulation_key),
        (PriceRecord.is_current.desc(), PriceRecord.price_id.desc()),
        _save_price,
        _show_price,
        {
            "mrp": lambda: PriceRecord.price_type == PriceType.MRP,
            "ceiling": lambda: PriceRecord.price_type == PriceType.CEILING_PRICE,
            "expired": _expired,
            "history": lambda: PriceRecord.is_current.is_(False),
            "outdated": _outdated(PriceRecord),
        },
    ),
    Kind(
        "qr-codes",
        "code",
        MedicineQrCode,
        shapes.CodeRequest,
        shapes.CodeRecord,
        lambda: select(MedicineQrCode).join(MedicineQrCode.medicine),
        (
            Medicine.medicine_name,
            MedicineQrCode.gtin,
            MedicineQrCode.serial_number,
            MedicineQrCode.code_text,
        ),
        (Medicine.medicine_name, MedicineQrCode.qr_id),
        _save_code,
        _show_code,
        {"inactive": lambda: MedicineQrCode.is_active.is_(False)},
    ),
    Kind(
        "rare-medicines",
        "medicine",
        RareMedicine,
        shapes.RareRequest,
        shapes.RareRecord,
        lambda: select(RareMedicine).join(RareMedicine.medicine),
        (Medicine.medicine_name, Medicine.generic_name, RareMedicine.associated_diseases),
        (Medicine.medicine_name,),
        _save_rare,
        _show_rare,
        {
            "outdated": _outdated(RareMedicine),
            "hidden": lambda: RareMedicine.is_listed.is_(False),
        },
    ),
    Kind(
        "country-status",
        "country record",
        CountryStatus,
        shapes.CountryRequest,
        shapes.CountryRecord,
        lambda: select(CountryStatus).join(
            Medicine, Medicine.medicine_id == CountryStatus.medicine_id
        ),
        (Medicine.medicine_name, Medicine.generic_name, CountryStatus.country_name),
        (Medicine.medicine_name, CountryStatus.country_code),
        _save_for_medicine(CountryStatus),
        _show_for_medicine,
        {"outdated": _outdated(CountryStatus)},
    ),
    Kind(
        "availability",
        "supply record",
        AvailabilityRecord,
        shapes.SupplyRequest,
        shapes.SupplyRecord,
        lambda: select(AvailabilityRecord).join(
            Medicine, Medicine.medicine_id == AvailabilityRecord.medicine_id
        ),
        (Medicine.medicine_name, Medicine.generic_name, AvailabilityRecord.country_code),
        (Medicine.medicine_name, AvailabilityRecord.country_code),
        _save_for_medicine(AvailabilityRecord),
        _show_for_medicine,
        {"outdated": _outdated(AvailabilityRecord)},
    ),
    Kind(
        "clinical-trials",
        "trial",
        ClinicalTrial,
        shapes.TrialRequest,
        shapes.TrialRecord,
        lambda: select(ClinicalTrial).join(
            Medicine, Medicine.medicine_id == ClinicalTrial.medicine_id
        ),
        (Medicine.medicine_name, Medicine.generic_name, ClinicalTrial.trial_number),
        (Medicine.medicine_name, ClinicalTrial.trial_number),
        _save_for_medicine(ClinicalTrial),
        _show_for_medicine,
        {"outdated": _outdated(ClinicalTrial)},
    ),
    Kind(
        "sources",
        "source",
        DataSource,
        shapes.SourceRequest,
        shapes.SourceRecord,
        lambda: select(DataSource),
        (DataSource.name, DataSource.code, DataSource.publisher),
        (DataSource.name,),
        _save_source,
        lambda _db, row: _columns(row),
    ),
)
for _kind in KINDS:
    mount(_kind)


def needs_attention(db: Session) -> dict[str, int]:
    """How many records of each kind nobody has compared with their source for a long time, and
    how many prices have ended."""
    found = {}
    for kind in KINDS:
        for state in ("outdated", "expired"):
            if state in kind.states:
                query = kind.query().where(kind.states[state]()).subquery()
                found[f"{kind.path}:{state}"] = db.scalar(select(func.count()).select_from(query))
    return found
