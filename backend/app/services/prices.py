"""Price comparison for a package that was checked.

Only the exact same formulation is compared: equal ingredients, strengths, dosage form, route and
release type (services/formulation.py). The maximum retail price of a product and the ceiling
price of a formulation are two different things and are never mixed.
"""

import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database.models import (
    ActiveIngredient,
    Medicine,
    MedicineIngredient,
    PriceComparison,
    PriceRecord,
    PriceType,
    User,
    Verification,
)
from app.services.formulation import (
    dosage_form,
    formulation_key,
    ingredient_name,
    strength_value,
    usual_route,
)

MOST_PRODUCTS = 10
_CENT = Decimal("0.01")
_DOSE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:mg|mcg|g|iu|%)(?:\s*/\s*\d*\s*(?:ml|g|dose))?", re.I)
_FORM = re.compile(r"\b(tablets?|capsules?|syrup|cream|ointment|gel|inhaler)\b", re.I)
_OTHER_RELEASE = re.compile(
    r"\b(sr|er|xr|xl|cr|mr|od|sustained|extended|modified|prolonged|controlled|delayed|"
    r"gastro|enteric|dispersible|effervescent|chewable|orodispersible)\b",
    re.I,
)
STOCK_NOTE = "A listed price does not mean that a pharmacy has the medicine in stock today."
MRP_NOTE = (
    "The maximum retail price (MRP) is the most a shop may ask for one pack. The ceiling price is "
    "the legal limit for one unit of a formulation. They are not the same and are not compared."
)
DOCTOR_NOTE = "Ask a doctor or pharmacist before you change to another product."


@dataclass(frozen=True)
class Formulation:
    key: str
    ingredients: list[dict]
    form: str
    route: str
    release: str

    def shown(self) -> dict:
        return {
            "ingredients": self.ingredients,
            "dosage_form": self.form,
            "route": self.route,
            "release_type": self.release,
        }


def _of(medicine: Medicine) -> Formulation | None:
    if not medicine.formulation_key:
        return None
    parts = [{"name": item.name, "strength": item.strength} for item in medicine.ingredients]
    return Formulation(
        medicine.formulation_key,
        parts,
        medicine.dosage_form,
        medicine.route,
        medicine.release_type,
    )


def _printed(db: Session, verification: Verification) -> Formulation | None:
    """From the package itself, when its brand is not in the records.

    Only for a plain product with exactly one known ingredient, one strength and one form in
    print. Anything that could mean another release type or a combination gives no answer.
    """
    analysis = json.loads(verification.details.ai_analysis or "{}")
    lines = [line["text"] for line in (analysis.get("ocr") or {}).get("lines", [])]
    stated = verification.details.ocr_composition
    text = " ".join([*lines, stated or ""])
    if _OTHER_RELEASE.search(text):
        return None
    plain = f" {ingredient_name(text)} "
    known = db.scalars(select(ActiveIngredient.name)).all()
    names = [name for name in known if f" {name.lower()} " in re.sub(r"[^a-z0-9.%]+", " ", plain)]
    # "Paracetamol" is also in "Paracetamol sodium": the longest name counts.
    names = [n for n in names if not any(n != o and n.lower() in o.lower() for o in names)]
    doses = {strength_value(dose): dose for dose in _DOSE.findall(text)} if names else {}
    doses.pop(None, None)
    forms = {dosage_form(form) for form in _FORM.findall(text)}
    if len(names) != 1 or len(doses) != 1 or len(forms) != 1:
        return None
    (dose,), (form,) = doses.values(), forms
    route = usual_route(form)
    key = formulation_key([(names[0], dose)], form, route, "Conventional")
    if key is None:
        return None
    parts = [{"name": names[0], "strength": dose}]
    return Formulation(key, parts, form.capitalize(), route, "Conventional")


def current_prices(db: Session, key: str, today: date) -> dict[int, PriceRecord]:
    """The price to show for each product of this formulation: the most recent one."""
    query = (
        select(PriceRecord)
        .join(PriceRecord.medicine)
        .options(
            joinedload(PriceRecord.source),
            joinedload(PriceRecord.medicine).options(
                joinedload(Medicine.maker),
                joinedload(Medicine.source),
                selectinload(Medicine.ingredients).joinedload(MedicineIngredient.ingredient),
            ),
        )
        .where(
            Medicine.formulation_key == key,
            PriceRecord.price_type == PriceType.MRP,
            PriceRecord.is_current.is_(True),
            or_(PriceRecord.valid_until.is_(None), PriceRecord.valid_until >= today),
        )
        .order_by(PriceRecord.effective_date, PriceRecord.price_id)
    )
    return {price.medicine_id: price for price in db.scalars(query)}


def compare(
    db: Session, verification: Verification, user: User | None, today: date | None = None
) -> dict:
    """Also notes that this comparison was made. The caller commits."""
    today = today or datetime.now(UTC).date()
    medicine = verification.medicine
    formulation = _of(medicine) if medicine else _printed(db, verification)
    name = medicine.medicine_name if medicine else verification.details.ocr_medicine_name
    if formulation is None:
        return _without(verification, name, medicine)

    prices = current_prices(db, formulation.key, today)
    own = prices.pop(medicine.medicine_id, None) if medicine else None
    # Invented products are only compared with each other when there is nothing real.
    real = {number: p for number, p in prices.items() if not p.source.is_demo}
    others = _by_unit_price(list((real or prices).values()))
    shown = _spread(others, MOST_PRODUCTS - 1)
    scanned = _product(medicine, own, scanned=True) if medicine else _unlisted(verification, name)
    if not medicine:
        scanned |= {"composition": formulation.ingredients, "dosage_form": formulation.form}
    units = [p.unit_price for p in (own, *others) if p and p.unit_price]
    lowest, highest = (min(units), max(units)) if units else (None, None)
    savings = None
    if own and own.unit_price and own.units_per_pack:
        savings = ((own.unit_price - lowest) * own.units_per_pack).quantize(_CENT)
    compared = bool(units)
    db.add(
        PriceComparison(
            verification_id=verification.verification_id,
            user_id=user.user_id if user else None,
            medicine_id=medicine.medicine_id if medicine else None,
            products_shown=len(shown) + 1,
            lowest_unit_price=lowest,
            highest_unit_price=highest,
        )
    )
    return {
        "verification_id": verification.verification_id,
        "status": "compared" if compared else "no_prices",
        "explanation": None
        if compared
        else "No price is recorded for this formulation. Nothing was estimated.",
        "medicine_name": name,
        "formulation": formulation.shown(),
        "products": [scanned, *(_product(p.medicine, p, scanned=False) for p in shown)],
        "more": len(others) - len(shown),
        "lowest_unit_price": _rounded(lowest),
        "highest_unit_price": _rounded(highest),
        "savings_per_pack": savings,
        "ceiling": _ceiling(db, formulation.key, today),
        "notes": _notes(medicine, own, others, compared),
    }


def _without(verification: Verification, name: str | None, medicine: Medicine | None) -> dict:
    if medicine:
        status = "formulation_unknown"
        why = (
            f"The records do not say everything that is needed to find the same formulation of "
            f"{medicine.medicine_name}: the ingredients, each strength, the dosage form, the route "
            "and the release type."
        )
    else:
        status = "not_identified"
        why = (
            "The medicine on this package could not be identified for certain, so there is "
            "nothing to compare. A clearer photo of the front of the package can help."
        )
    return {
        "verification_id": verification.verification_id,
        "status": status,
        "explanation": why,
        "medicine_name": name,
        "formulation": None,
        "products": [],
        "more": 0,
        "lowest_unit_price": None,
        "highest_unit_price": None,
        "savings_per_pack": None,
        "ceiling": None,
        "notes": [],
    }


def _notes(medicine, own: PriceRecord | None, others: list[PriceRecord], compared: bool) -> list:
    notes = []
    if medicine is None:
        notes.append(
            "This brand is not in the medicine list. The formulation was read from the package, "
            "so compare the ingredient and strength with the print yourself."
        )
    if compared and own is None:
        notes.append(
            "No price is recorded for the scanned product, so no saving can be calculated. "
            "Compare the prices with the one printed on your package."
        )
    if own and own.source.is_demo:
        notes.append("The price of the scanned product is invented, for demonstration only.")
    if any(price.source.is_demo for price in others):
        notes.append("The other products and their prices are invented, for demonstration only.")
    if compared and len(others) + 1 < 5:
        notes.append("Only a few products of exactly this formulation are recorded.")
    return [*notes, MRP_NOTE, STOCK_NOTE, DOCTOR_NOTE]


def _by_unit_price(prices: list[PriceRecord]) -> list[PriceRecord]:
    """Without a unit price a product cannot be ranked, so those come last."""
    return sorted(
        prices,
        key=lambda p: (p.unit_price is None, p.unit_price or 0, p.medicine.medicine_name),
    )


def _spread(ranked: list[PriceRecord], most: int) -> list[PriceRecord]:
    """The cheapest, the dearest and some evenly between, so that the range stays honest."""
    if len(ranked) <= most:
        return ranked
    step = (len(ranked) - 1) / (most - 1)
    return [ranked[round(i * step)] for i in range(most)]


def _rounded(amount: Decimal | None) -> Decimal | None:
    return None if amount is None else amount.quantize(_CENT)


def _product(medicine: Medicine, price: PriceRecord | None, *, scanned: bool) -> dict:
    return {
        "medicine_id": medicine.medicine_id,
        "medicine_name": medicine.medicine_name,
        "generic_name": medicine.generic_name,
        "composition": [
            {"name": item.name, "strength": item.strength} for item in medicine.ingredients
        ],
        "manufacturer": medicine.manufacturer,
        "dosage_form": medicine.dosage_form,
        "is_scanned": scanned,
        "is_demo": medicine.is_demo,
        "price": _price(price) if price else None,
    }


def _unlisted(verification: Verification, name: str | None) -> dict:
    return {
        "medicine_id": None,
        "medicine_name": name or "Your package",
        "generic_name": None,
        "manufacturer": verification.details.ocr_manufacturer,
        "is_scanned": True,
        "is_demo": False,
        "price": None,
    }


def _price(price: PriceRecord) -> dict:
    same = (
        "currency pack_size unit_name source source_url source_reference effective_date"
        " last_verified"
    )
    return {
        **{name: getattr(price, name) for name in same.split()},
        "mrp": price.amount,
        "unit_price": _rounded(price.unit_price),
    }


def _ceiling(db: Session, key: str, today: date) -> PriceRecord | None:
    return db.scalar(
        select(PriceRecord)
        .options(joinedload(PriceRecord.source))
        .where(
            PriceRecord.formulation_key == key,
            PriceRecord.price_type == PriceType.CEILING_PRICE,
            PriceRecord.is_current.is_(True),
            or_(PriceRecord.valid_until.is_(None), PriceRecord.valid_until >= today),
        )
        .order_by(PriceRecord.effective_date.desc(), PriceRecord.price_id.desc())
        .limit(1)
    )
