"""Finds the active ingredients that are printed on a package.

Most products are in no list that an application may use, but nearly every package names its
ingredients. With them the result page can say what a medicine is for, even when there is no record
of the product. It has no influence on the answer.
"""

import re
import unicodedata

from rapidfuzz.distance import Hamming
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import ActiveIngredient, Medicine, MedicineInformation
from app.services.formulation import SAME_INGREDIENT
from app.services.parsing import OcrResult

MOST = 4
# Parts of a name that many ingredients share.
SALTS = {
    *("hydrochloride", "tetrahydrochloride", "potassium", "sodium", "calcium", "magnesium"),
    *("maleate", "besylate", "acid", "alfa", "beta", "cilexetil", "glycerol", "abeparvovec"),
}
SHORTEST = 7
LONG = 9  # from this length one misread letter is allowed


def printed_ingredients(
    db: Session, text: OcrResult, medicine: Medicine | None, settings: Settings
) -> list[str]:
    """Names from the records, in the order of the package."""
    if medicine and medicine.ingredients:
        return [item.ingredient.name for item in medicine.ingredients][:MOST]
    known = {
        word: name for name in db.scalars(select(ActiveIngredient.name)) for word in _key(name)
    }
    known |= {
        _plain(other): name
        for other, shared in SAME_INGREDIENT.items()
        for name in known.values()
        if name.lower() == shared
    }
    found: list[str] = []
    for line in text.lines:
        if line.confidence < settings.ocr_min_confidence:
            continue
        for word in re.findall(r"[^\W\d_]+", line.text):
            name = _closest(_plain(word), known)
            if name and name not in found:
                found.append(name)
    return found[:MOST]


def about_ingredients(db: Session, names: list[str]) -> list[dict]:
    """What the sources say they are used for."""
    if not names:
        return []
    rows = db.scalars(
        select(MedicineInformation)
        .join(MedicineInformation.ingredient)
        .where(ActiveIngredient.name.in_(names))
        .order_by(MedicineInformation.information_id)
    )
    texts = {row.ingredient.name: row for row in reversed(list(rows))}
    return [
        {
            "name": name,
            "uses": texts[name].uses if name in texts else None,
            "source": texts[name].source.name if name in texts else None,
        }
        for name in names
    ]


def _key(name: str) -> list[str]:
    """The word that tells an ingredient apart: "Metformin hydrochloride" is found by its first."""
    words = [_plain(word) for word in name.split() if word.lower() not in SALTS]
    return [word for word in words if len(word) >= SHORTEST][:1]


def _plain(word: str) -> str:
    """Without accents and the endings of other languages: "Paracétamol", "Amoxicilline"."""
    letters = unicodedata.normalize("NFKD", word.lower())
    letters = "".join(letter for letter in letters if letter.isalpha() and letter.isascii())
    return re.sub(r"ique$", "ic", letters).removesuffix("e")


def _closest(word: str, known: dict[str, str]) -> str | None:
    if len(word) < SHORTEST:
        return None
    if word in known:
        return known[word]
    if len(word) < LONG:
        return None
    # Only one letter for another. Prednisone and prednisolone must stay apart.
    close = {
        name
        for other, name in known.items()
        if other[:3] == word[:3] and len(other) == len(word) and Hamming.distance(word, other) == 1
    }
    return close.pop() if len(close) == 1 else None
