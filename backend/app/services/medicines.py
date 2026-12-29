"""Reads the central medicine records for the search, the medicine pages and the scanner."""

import re
from collections.abc import Iterable

from sqlalchemy import ColumnElement, Select, case, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database.models import (
    ActiveIngredient,
    AvailabilityRecord,
    CountryStatus,
    Manufacturer,
    Medicine,
    MedicineInformation,
    MedicineIngredient,
    PriceRecord,
    PriceType,
    RareMedicine,
)
from app.errors import ApiError
from app.services.formulation import SAME_INGREDIENT

INDIA = "IN"
_MOST_SUGGESTIONS = 8


def medicine_ref(medicine: Medicine) -> dict:
    names = "medicine_id medicine_name brand_name generic_name manufacturer strength dosage_form"
    return {name: getattr(medicine, name) for name in (*names.split(), "is_demo")}


def profile(medicine: Medicine) -> dict:
    names = (
        "route release_type therapeutic_category source source_url source_reference last_verified"
        " updated_at ingredients"
    )
    return {
        **medicine_ref(medicine),
        **{name: getattr(medicine, name) for name in names.split()},
        "manufacturer_country": medicine.maker.country,
        "manufacturer_address": medicine.maker.address,
    }


def find_medicine(db: Session, medicine_id: int) -> Medicine:
    medicine = db.scalar(
        select(Medicine)
        .options(
            joinedload(Medicine.maker),
            joinedload(Medicine.source),
            selectinload(Medicine.ingredients).joinedload(MedicineIngredient.ingredient),
        )
        .where(Medicine.medicine_id == medicine_id)
    )
    if medicine is None:
        raise ApiError(404, "medicine_not_found", "There is no such medicine.")
    return medicine


# --- Search ----------------------------------------------------------------------


def search_words(text: str) -> list[str]:
    """Words of the search, with the name of an ingredient that has two exchanged for ours."""
    plain = " ".join(text.lower().split())
    for other, ours in SAME_INGREDIENT.items():
        plain = re.sub(rf"\b{re.escape(other)}\b", ours, plain)
    return plain.split()[:8]


def _with_ingredient(word: str) -> ColumnElement[bool]:
    return Medicine.ingredients.any(
        MedicineIngredient.ingredient.has(ActiveIngredient.name.icontains(word, autoescape=True))
    )


def named(words: Iterable[str], extra: Iterable[ColumnElement] = ()) -> list[ColumnElement[bool]]:
    """Every word has to be in one of the names, so "para 500" finds Paracetamol 500 mg."""
    columns = (
        Medicine.medicine_name,
        Medicine.brand_name,
        Medicine.generic_name,
        Medicine.strength,
        *extra,
    )
    return [
        or_(*(c.icontains(word, autoescape=True) for c in columns), _with_ingredient(word))
        for word in words
    ]


def search(
    db: Session, q: str, manufacturer: str | None, limit: int, offset: int
) -> tuple[int, list[dict]]:
    words = search_words(q)
    query = select(Medicine).join(Medicine.maker).where(*named(words))
    if manufacturer:
        query = query.where(Manufacturer.name.icontains(manufacturer.strip(), autoescape=True))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    whole = " ".join(words)
    # Names that start with the search words come first, then the invented ones last.
    starts = case(
        (func.lower(Medicine.medicine_name).startswith(whole, autoescape=True), 0),
        (func.lower(Medicine.brand_name).startswith(whole, autoescape=True), 0),
        (func.lower(Medicine.generic_name).startswith(whole, autoescape=True), 1),
        else_=2,
    )
    demo = case((Medicine.source.has(is_demo=True), 1), else_=0)
    ordered = query.options(
        joinedload(Medicine.maker),
        joinedload(Medicine.source),
        selectinload(Medicine.ingredients).joinedload(MedicineIngredient.ingredient),
    ).order_by(starts, demo, Medicine.medicine_name, Medicine.medicine_id)
    found = db.scalars(ordered.limit(limit).offset(offset)).unique().all()
    numbers = [medicine.medicine_id for medicine in found]
    rare = set(
        db.scalars(select(RareMedicine.medicine_id).where(RareMedicine.medicine_id.in_(numbers)))
    )
    informed = _with_information(db, found)
    return total, [
        {
            **medicine_ref(medicine),
            "therapeutic_category": medicine.therapeutic_category,
            "source_name": medicine.source.name if medicine.source else None,
            "is_rare": medicine.medicine_id in rare,
            "has_information": medicine.medicine_id in informed,
            "matched": _matched(medicine, words),
        }
        for medicine in found
    ]


def _matched(medicine: Medicine, words: list[str]) -> str | None:
    names = {
        "brand": medicine.brand_name,
        "generic": medicine.generic_name,
        "ingredient": " ".join(item.name for item in medicine.ingredients),
        "medicine": medicine.medicine_name,
    }
    first = words[0] if words else ""
    return next((kind for kind, name in names.items() if name and first in name.lower()), None)


def _with_information(db: Session, medicines: Iterable[Medicine]) -> set[int]:
    of = {m.medicine_id: {i.ingredient_id for i in m.ingredients} for m in medicines}
    ingredients = set().union(*of.values()) if of else set()
    rows = db.execute(
        select(MedicineInformation.medicine_id, MedicineInformation.ingredient_id).where(
            or_(
                MedicineInformation.medicine_id.in_(of),
                MedicineInformation.ingredient_id.in_(ingredients),
            )
        )
    ).all()
    own, by_ingredient = {row[0] for row in rows}, {row[1] for row in rows}
    return {number for number, parts in of.items() if number in own or parts & by_ingredient}


def suggest(db: Session, q: str, rare_only: bool) -> list[dict]:
    """Names that contain the text. Those that start with it come first."""
    text = " ".join(q.lower().split())
    text = SAME_INGREDIENT.get(text, text)
    found: dict[str, dict] = {}  # a brand that is also a medicine name is shown once
    for kind, column in (
        ("ingredient", ActiveIngredient.name),
        ("brand", Medicine.brand_name),
        ("generic", Medicine.generic_name),
        ("medicine", Medicine.medicine_name),
    ):
        query = select(column).where(column.icontains(text, autoescape=True)).distinct()
        if kind == "ingredient":
            query = query.join(MedicineIngredient).join(MedicineIngredient.medicine)
        if rare_only:
            query = query.join(RareMedicine, RareMedicine.medicine_id == Medicine.medicine_id)
        starts = case((func.lower(column).startswith(text, autoescape=True), 0), else_=1)
        # DISTINCT needs the order in the selected columns.
        rows = db.execute(query.add_columns(starts).order_by(starts, column).limit(12))
        for name, _ in rows:
            found.setdefault(name.lower(), {"text": name, "kind": kind})
    entries = sorted(found.items(), key=lambda e: (not e[0].startswith(text), len(e[0]), e[0]))
    return [entry for _, entry in entries[:_MOST_SUGGESTIONS]]


# --- One medicine ------------------------------------------------------------------


def information_about(db: Session, medicine: Medicine) -> list[dict]:
    """The texts about this medicine, then those about its ingredients."""
    ingredients = [item.ingredient_id for item in medicine.ingredients]
    rows = db.scalars(
        select(MedicineInformation)
        .options(
            joinedload(MedicineInformation.source),
            joinedload(MedicineInformation.ingredient),
            selectinload(MedicineInformation.interactions),
        )
        .where(
            or_(
                MedicineInformation.medicine_id == medicine.medicine_id,
                MedicineInformation.ingredient_id.in_(ingredients),
            )
        )
        .order_by(MedicineInformation.medicine_id.is_(None), MedicineInformation.information_id)
    )
    names = (
        "information_id basis jurisdiction classification uses mechanism side_effects precautions"
        " contraindications storage source source_url source_reference source_updated last_verified"
    )
    return [
        {
            **{name: getattr(row, name) for name in names.split()},
            "about": row.ingredient.name if row.ingredient else medicine.medicine_name,
            "interactions": [
                f"{item.interacts_with}: {item.description}"
                if item.interacts_with
                else item.description
                for item in row.interactions
            ],
        }
        for row in rows
    ]


def medicine_page(db: Session, medicine_id: int) -> dict:
    medicine = find_medicine(db, medicine_id)
    sizes = db.scalars(
        select(PriceRecord)
        .options(joinedload(PriceRecord.source))
        .where(
            PriceRecord.medicine_id == medicine_id,
            PriceRecord.price_type == PriceType.MRP,
            PriceRecord.pack_size.is_not(None),
        )
        .order_by(PriceRecord.price_id.desc())
    )
    by_size = {price.pack_size: price.source.name for price in sizes}
    same = 0
    if medicine.formulation_key:
        same = db.scalar(
            select(func.count()).where(
                Medicine.formulation_key == medicine.formulation_key,
                Medicine.medicine_id != medicine_id,
            )
        )
    return {
        **profile(medicine),
        "information": information_about(db, medicine),
        "package_sizes": [{"pack_size": size, "source_name": by} for size, by in by_size.items()],
        "other_strengths": [medicine_ref(other) for other in _other_strengths(db, medicine)],
        "same_formulation": same,
        "is_rare": bool(
            db.scalar(select(RareMedicine.rare_id).where(RareMedicine.medicine_id == medicine_id))
        ),
    }


def _other_strengths(db: Session, medicine: Medicine) -> list[Medicine]:
    """The same brand of the same company in another strength."""
    if not medicine.brand_name:
        return []
    query = select(Medicine).where(
        Medicine.brand_name == medicine.brand_name,
        Medicine.manufacturer_id == medicine.manufacturer_id,
        Medicine.medicine_id != medicine.medicine_id,
    )
    ordered = query.order_by(Medicine.medicine_name).limit(10)
    shown = joinedload(Medicine.maker), joinedload(Medicine.source)
    return list(db.scalars(ordered.options(*shown)))


# --- Rare-disease medicines ----------------------------------------------------------

# Each label is one fact. Which table and column it stands in, and its value there.
_LABELS = {
    "APPROVED_IN_COUNTRY": CountryStatus.approval_status,
    "INVESTIGATIONAL": CountryStatus.approval_status,
    "NOT_APPROVED_IN_SOURCE": CountryStatus.approval_status,
    "STATUS_UNKNOWN": CountryStatus.approval_status,
    "MARKETED": CountryStatus.marketing_status,
    "ORPHAN_DESIGNATED": CountryStatus.orphan_status,
    "SUPPLY_CONFIRMED": AvailabilityRecord.supply_status,
    "SUPPLY_NOT_CONFIRMED": AvailabilityRecord.supply_status,
}
RARE_STATUSES = tuple(_LABELS)


def _with_status(status: str | None, country: str | None) -> ColumnElement[bool]:
    """Medicines with this label, in this country if one is given."""
    column = _LABELS[status] if status else CountryStatus.approval_status
    table = column.class_
    query = select(table.medicine_id)
    if status:
        query = query.where(column == status)
    if country:
        query = query.where(table.country_code == country)
        if not status:  # only a country: the ones approved there
            query = query.where(CountryStatus.approval_status == "APPROVED_IN_COUNTRY")
    return Medicine.medicine_id.in_(query)


def _listed() -> Select[tuple[RareMedicine]]:
    return (
        select(RareMedicine)
        .join(RareMedicine.medicine)
        .join(Medicine.maker)
        .where(RareMedicine.is_listed.is_(True))
    )


def rare_search(
    db: Session,
    q: str | None,
    manufacturer: str | None,
    country: str | None,
    status: str | None,
    limit: int,
    offset: int,
) -> tuple[int, list[dict]]:
    """By medicine, brand or ingredient. The names of diseases are not searched on purpose: this
    is a list of medicines, and nobody should find a treatment for themselves here."""
    query = _listed()
    if q and q.strip():
        query = query.where(*named(search_words(q), (RareMedicine.other_brands,)))
    if manufacturer:
        query = query.where(Manufacturer.name == manufacturer)
    if status or country:
        query = query.where(_with_status(status, country))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    ordered = query.options(
        joinedload(RareMedicine.medicine).options(
            joinedload(Medicine.maker), joinedload(Medicine.source)
        )
    ).order_by(Medicine.medicine_name)
    found = db.scalars(ordered.limit(limit).offset(offset)).all()
    approvals: dict[int, dict[str, str]] = {}
    numbers = [rare.medicine_id for rare in found]
    for row in db.scalars(select(CountryStatus).where(CountryStatus.medicine_id.in_(numbers))):
        approvals.setdefault(row.medicine_id, {})[row.country_code] = row.approval_status
    return total, [
        {
            **medicine_ref(rare.medicine),
            "therapeutic_category": rare.medicine.therapeutic_category,
            "other_brands": rare.other_brands,
            "diseases": diseases(rare.associated_diseases),
            "approvals": approvals.get(rare.medicine_id, {}),
            "last_verified": rare.last_verified,
        }
        for rare in found
    ]


def diseases(text: str) -> list[dict]:
    """ "Gaucher disease (ORPHA:355); Fabry disease (ORPHA:324)" as a list."""
    parts = [part.strip() for part in text.split(";") if part.strip()]
    found = [re.fullmatch(r"(.*?)\s*\(ORPHA:(\d+)\)", part) for part in parts]
    return [
        {"name": match[1] if match else part, "orpha": match[2] if match else None}
        for part, match in zip(parts, found, strict=True)
    ]


def rare_filters(db: Session) -> dict:
    makers = db.scalars(
        select(Manufacturer.name)
        .join(Medicine, Medicine.manufacturer_id == Manufacturer.manufacturer_id)
        .join(RareMedicine, RareMedicine.medicine_id == Medicine.medicine_id)
        .where(RareMedicine.is_listed.is_(True))
        .distinct()
        .order_by(Manufacturer.name)
    )
    countries = db.execute(
        select(CountryStatus.country_code, func.min(CountryStatus.country_name))
        .group_by(CountryStatus.country_code)
        .order_by(func.min(CountryStatus.country_name))
    )
    return {
        "manufacturers": list(makers),
        "countries": [{"code": code, "name": name} for code, name in countries],
    }


def rare_page(db: Session, medicine_id: int) -> dict:
    rare = db.scalar(
        select(RareMedicine)
        .options(joinedload(RareMedicine.source))
        .where(RareMedicine.medicine_id == medicine_id, RareMedicine.is_listed.is_(True))
    )
    if rare is None:
        raise ApiError(404, "medicine_not_found", "There is no such medicine in this list.")
    medicine = find_medicine(db, medicine_id)

    def by_country(table) -> list:
        rows = select(table).where(table.medicine_id == medicine_id).order_by(table.country_code)
        return list(db.scalars(rows.options(joinedload(table.source))))

    statuses, supplies = by_country(CountryStatus), by_country(AvailabilityRecord)
    return {
        **profile(medicine),
        "other_brands": rare.other_brands,
        "atc_code": rare.atc_code,
        "diseases": diseases(rare.associated_diseases),
        "diseases_source": rare.source,
        "diseases_source_url": rare.source_url,
        "india": next((s for s in statuses if s.country_code == INDIA), None),
        "india_supply": next((s for s in supplies if s.country_code == INDIA), None),
        "international": [s for s in statuses if s.country_code != INDIA],
        "international_supply": [s for s in supplies if s.country_code != INDIA],
        "information": information_about(db, medicine),
    }
