"""Decides which medicines are the same formulation.

Two medicines are only called the same when all of this is known and equal: the active
ingredients, the strength of each, the dosage form, the route and the release type. The key made
here holds exactly that. If one part is missing there is no key, and nothing to compare with.
"""

import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation

# Different names for one ingredient. Salts are not the same thing and are not in here.
SAME_INGREDIENT = {
    "acetaminophen": "paracetamol",
    "amoxycillin": "amoxicillin",
    "albuterol": "salbutamol",
    "dextromethorphan hydrobromide": "dextromethorphan",
    "epinephrine": "adrenaline",
}
_FORMS = {
    "tablets": "tablet",
    "film-coated tablet": "tablet",
    "film coated tablet": "tablet",
    "film-coated tablets": "tablet",
    "capsules": "capsule",
    "hard capsule": "capsule",
    "inhalation": "inhaler",
}
# The usual route of a form, for records that do not name it. A form with several has none here.
_ROUTES = {
    "tablet": "Oral",
    "capsule": "Oral",
    "syrup": "Oral",
    "oral solution": "Oral",
    "oral suspension": "Oral",
    "cream": "Topical",
    "ointment": "Topical",
    "gel": "Topical",
    "inhaler": "Inhalation",
}
_IN_MCG = {"mcg": 1, "µg": 1, "ug": 1, "mg": 1000, "g": 1_000_000}
_AMOUNT = re.compile(
    r"^(\d+(?:\.\d+)?)\s*(mcg|µg|ug|mg|g|iu|units?|%|percent)"
    r"(?:\s*/\s*(\d+(?:\.\d+)?)?\s*(ml|g|dose))?$"
)
MAX_KEY = 400


def ingredient_name(text: str) -> str:
    """Lower case with single spaces, and one name for ingredients that have two."""
    plain = " ".join(text.lower().split())
    return SAME_INGREDIENT.get(plain, plain)


def strength_value(text: str | None) -> str | None:
    """Equal for equal strengths: 0.5 g and 500 mg, or 120 mg/5 ml and 24 mg/ml."""
    found = _AMOUNT.match(" ".join((text or "").lower().replace(",", ".").split()))
    if not found:
        return None
    number, unit, per, per_unit = found.groups()
    try:
        amount = Decimal(number) * _IN_MCG.get(unit, 1)
        if per_unit:
            amount /= Decimal(per or 1)
    except (InvalidOperation, ZeroDivisionError):
        return None
    kind = "mcg" if unit in _IN_MCG else {"percent": "%", "units": "unit"}.get(unit, unit)
    # Rounded, or 1/3 would never equal itself after another way of writing it.
    value = f"{amount.quantize(Decimal('0.0001')).normalize():f}"
    return f"{value}{kind}" + (f"/{per_unit}" if per_unit else "")


def dosage_form(text: str | None) -> str | None:
    plain = " ".join((text or "").lower().split())
    return _FORMS.get(plain, plain) or None


def usual_route(form: str | None) -> str | None:
    return _ROUTES.get(dosage_form(form) or "")


def formulation_key(
    ingredients: Iterable[tuple[str, str | None]],
    form: str | None,
    route: str | None,
    release: str | None,
) -> str | None:
    """`ingredients` are names with their strengths, in any order."""
    parts = [(ingredient_name(name), strength_value(strength)) for name, strength in ingredients]
    known_form = dosage_form(form)
    if not parts or not known_form or not route or not release or not all(s for _, s in parts):
        return None
    amounts = "+".join(sorted(f"{name}={strength}" for name, strength in parts))
    key = f"{amounts}|{known_form}|{route.strip().lower()}|{release.strip().lower()}"
    return key if len(key) <= MAX_KEY else None


def split_composition(generic: str | None, strength: str | None) -> list[tuple[str, str | None]]:
    """ "Irbesartan and amlodipine", "150 mg / 5 mg" gives both with their own strength.

    If the numbers of names and strengths differ, nobody can say what belongs together, so the
    strengths stay empty.
    """
    names = [n.strip() for n in re.split(r"\s+and\s+|\s*[+;&]\s*|,\s*", generic or "") if n.strip()]
    if not names:
        return []
    if len(names) == 1:
        return [(names[0], strength or None)]
    amounts = [s.strip() for s in re.split(r"\s+[/+]\s+|\s*;\s*", strength or "") if s.strip()]
    if len(amounts) != len(names):
        return [(name, None) for name in names]
    return list(zip(names, amounts, strict=True))
