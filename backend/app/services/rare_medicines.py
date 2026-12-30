"""Reads the medicines for rare diseases and what is known about them in each country."""

import re

from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.errors import ApiError
from app.models import (
    AvailabilityRecord,
    ClinicalTrial,
    CountryStatus,
    Manufacturer,
    Medicine,
    RareMedicine,
    TrialStatus,
)
from app.services.medicines import (
    find_medicine,
    information_about,
    medicine_ref,
    named,
    profile,
    search_words,
)

INDIA, INDIA_NAME = "IN", "India"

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


def _in_trials(country: str | None) -> ColumnElement[bool]:
    """Medicines with a trial that is going on, in this country if one is given."""
    query = select(ClinicalTrial.medicine_id).where(ClinicalTrial.trial_status != TrialStatus.ENDED)
    if country:
        name = select(func.min(CountryStatus.country_name)).filter_by(country_code=country)
        query = query.where(ClinicalTrial.countries.contains(name.scalar_subquery()))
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
        fits = _with_status(status, country)
        if status == "INVESTIGATIONAL":
            fits = or_(fits, _in_trials(country))
        query = query.where(fits)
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

    trials = db.scalars(
        select(ClinicalTrial)
        .options(joinedload(ClinicalTrial.source))
        .where(ClinicalTrial.medicine_id == medicine_id)
        .order_by(ClinicalTrial.registry_updated.desc(), ClinicalTrial.trial_id)
    ).all()
    statuses, supplies = by_country(CountryStatus), by_country(AvailabilityRecord)
    return {
        **profile(medicine),
        "other_brands": rare.other_brands,
        "atc_code": rare.atc_code,
        "official_site": rare.official_site,
        # Trials with a site in India first, then the newest.
        "trials": sorted(trials, key=lambda t: INDIA_NAME not in (t.countries or "").split("; ")),
        "diseases": diseases(rare.associated_diseases),
        "diseases_source": rare.source,
        "diseases_source_url": rare.source_url,
        "india": next((s for s in statuses if s.country_code == INDIA), None),
        "india_supply": next((s for s in supplies if s.country_code == INDIA), None),
        "international": [s for s in statuses if s.country_code != INDIA],
        "international_supply": [s for s in supplies if s.country_code != INDIA],
        "information": information_about(db, medicine),
    }
