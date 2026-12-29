"""Writes medicines so that ingredients, formulation and source always fit together.

The admin pages, the file import and the seed all go through here.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import (
    ActiveIngredient,
    DataSource,
    Manufacturer,
    Medicine,
    MedicineIngredient,
)
from app.services.formulation import (
    formulation_key,
    ingredient_name,
    split_composition,
    usual_route,
)


def find_or_add_manufacturer(
    db: Session, name: str, country: str | None = None, address: str | None = None
) -> Manufacturer:
    """The same company in other capitals or with other spaces is not added a second time."""
    plain = " ".join(name.split())
    found = db.scalar(select(Manufacturer).where(func.lower(Manufacturer.name) == plain.lower()))
    if found is None:
        found = Manufacturer(name=plain, country=country, address=address)
        db.add(found)
        db.flush()
    return found


def find_or_add_ingredient(db: Session, name: str) -> ActiveIngredient:
    plain = ingredient_name(name)
    found = db.scalar(select(ActiveIngredient).where(func.lower(ActiveIngredient.name) == plain))
    if found is None:
        found = ActiveIngredient(name=plain[:1].upper() + plain[1:])
        db.add(found)
        db.flush()
    return found


def set_ingredients(
    db: Session, medicine: Medicine, ingredients: list[tuple[str, str | None]]
) -> None:
    """Replaces the ingredients, and the formulation key that follows from them."""
    wanted = {}
    for name, strength in ingredients:
        wanted.setdefault(find_or_add_ingredient(db, name).ingredient_id, strength)
    present = {item.ingredient_id: item for item in medicine.ingredients}
    for number, item in present.items():
        if number not in wanted:
            medicine.ingredients.remove(item)
    for position, (number, strength) in enumerate(wanted.items()):
        item = present.get(number)
        if item is None:
            item = MedicineIngredient(ingredient=db.get(ActiveIngredient, number))
            medicine.ingredients.append(item)
        item.strength, item.position = strength, position
    set_formulation(medicine)


def set_formulation(medicine: Medicine) -> None:
    medicine.formulation_key = formulation_key(
        [(item.name, item.strength) for item in medicine.ingredients],
        medicine.dosage_form,
        medicine.route,
        medicine.release_type,
    )


def derive_ingredients(db: Session, medicine: Medicine) -> None:
    """For a record with only a generic name and a strength. The route follows from the form;
    the release type is never guessed."""
    medicine.route = medicine.route or usual_route(medicine.dosage_form)
    set_ingredients(db, medicine, split_composition(medicine.generic_name, medicine.strength))


def find_same(
    db: Session, name: str, manufacturer_id: int, strength: str | None, form: str | None
) -> Medicine | None:
    """The record that a new one would double."""
    query = select(Medicine).where(
        func.lower(Medicine.medicine_name) == " ".join(name.split()).lower(),
        Medicine.manufacturer_id == manufacturer_id,
    )

    def plain(text: str | None) -> str:
        return "".join((text or "").lower().split())

    return next(
        (
            medicine
            for medicine in db.scalars(query)
            if plain(medicine.strength) == plain(strength)
            and plain(medicine.dosage_form) == plain(form)
        ),
        None,
    )


def source_by_code(db: Session, code: str) -> DataSource:
    source = db.scalar(select(DataSource).where(DataSource.code == code))
    if source is None:
        raise LookupError(f"There is no data source {code}.")
    return source
