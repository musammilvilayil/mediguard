"""Reference data: medicines and their batches. Mounted under /admin, which checks the role."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.database.connection import get_db
from app.database.models import (
    DataSource,
    Manufacturer,
    Medicine,
    MedicineBatch,
    User,
    Verification,
)
from app.errors import ApiError
from app.routes.admin_manufacturers import find_or_add
from app.schemas.core import (
    BatchOut,
    BatchRequest,
    MedicineList,
    MedicineOut,
    MedicineRequest,
)
from app.services.audit import Event, record
from app.services.catalogue import derive_ingredients, find_same, set_ingredients
from app.services.formulation import usual_route
from app.services.parsing import normalize_batch

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]


@router.get("/medicines", response_model=MedicineList)
def list_medicines(
    db: Db,
    q: Annotated[str | None, Query(max_length=100, description="Name, maker or batch")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    query = select(Medicine).join(Medicine.maker)
    if q and q.strip():
        text = q.strip()
        with_batch = select(MedicineBatch.medicine_id).where(
            MedicineBatch.batch_number.icontains(text, autoescape=True)
        )
        query = query.where(
            or_(
                Medicine.medicine_name.icontains(text, autoescape=True),
                Medicine.generic_name.icontains(text, autoescape=True),
                Manufacturer.name.icontains(text, autoescape=True),
                Medicine.medicine_id.in_(with_batch),
            )
        )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    ordered = query.order_by(Medicine.medicine_name, Medicine.medicine_id)
    found = db.scalars(ordered.limit(limit).offset(offset)).all()
    return {"total": total, "items": [_with_count(db, medicine) for medicine in found]}


@router.post("/medicines", status_code=201, response_model=MedicineOut)
def add_medicine(body: MedicineRequest, user: CurrentUser, db: Db) -> dict:
    medicine = Medicine()
    _fill(db, medicine, body)
    db.flush()
    record(db, user, Event.MEDICINE_ADDED, medicine_id=medicine.medicine_id)
    db.commit()
    return _with_count(db, medicine)


@router.patch("/medicines/{medicine_id}", response_model=MedicineOut)
def change_medicine(medicine_id: int, body: MedicineRequest, user: CurrentUser, db: Db) -> dict:
    medicine = _find_medicine(db, medicine_id)
    _fill(db, medicine, body)
    record(db, user, Event.MEDICINE_CHANGED, medicine_id=medicine_id)
    db.commit()
    return _with_count(db, medicine)


def _fill(db: Session, medicine: Medicine, body: MedicineRequest) -> None:
    maker = find_or_add(db, body.manufacturer)
    same = find_same(db, body.medicine_name, maker.manufacturer_id, body.strength, body.dosage_form)
    if same and same is not medicine:
        raise ApiError(
            409,
            "duplicate_medicine",
            f"{same.medicine_name} of {maker.name} is already in the records.",
        )
    if body.source_id and db.get(DataSource, body.source_id) is None:
        raise ApiError(422, "invalid_input", "Choose a source from the records.")
    medicine.maker = maker
    for name, value in body.model_dump(exclude={"manufacturer", "ingredients"}).items():
        setattr(medicine, name, value)
    medicine.last_verified = datetime.now(UTC).date()
    db.add(medicine)
    db.flush()
    if body.ingredients:
        medicine.route = medicine.route or usual_route(medicine.dosage_form)
        set_ingredients(db, medicine, [(item.name, item.strength) for item in body.ingredients])
    else:
        derive_ingredients(db, medicine)


@router.delete("/medicines/{medicine_id}", status_code=204)
def delete_medicine(medicine_id: int, user: CurrentUser, db: Db) -> None:
    medicine = _find_medicine(db, medicine_id)
    if db.scalar(select(MedicineBatch.batch_id).where(MedicineBatch.medicine_id == medicine_id)):
        raise ApiError(409, "has_batches", "Delete this medicine's batches first.")
    if db.scalar(
        select(Verification.verification_id).where(Verification.medicine_id == medicine_id).limit(1)
    ):
        raise ApiError(409, "medicine_in_use", "Past checks name this medicine, so it stays.")
    db.delete(medicine)
    record(db, user, Event.MEDICINE_DELETED, medicine_id=medicine_id)
    db.commit()


@router.get("/medicines/{medicine_id}/batches", response_model=list[BatchOut])
def list_batches(medicine_id: int, db: Db) -> list[MedicineBatch]:
    _find_medicine(db, medicine_id)
    query = select(MedicineBatch).where(MedicineBatch.medicine_id == medicine_id)
    return list(db.scalars(query.order_by(MedicineBatch.batch_number)))


@router.post("/medicines/{medicine_id}/batches", status_code=201, response_model=BatchOut)
def add_batch(medicine_id: int, body: BatchRequest, user: CurrentUser, db: Db) -> MedicineBatch:
    _find_medicine(db, medicine_id)
    _refuse_duplicate(db, medicine_id, body.batch_number)
    batch = MedicineBatch(medicine_id=medicine_id, **body.model_dump())
    db.add(batch)
    return _save_batch(db, batch, user, Event.BATCH_ADDED)


@router.patch("/batches/{batch_id}", response_model=BatchOut)
def change_batch(batch_id: int, body: BatchRequest, user: CurrentUser, db: Db) -> MedicineBatch:
    batch = _find_batch(db, batch_id)
    _refuse_duplicate(db, batch.medicine_id, body.batch_number, except_id=batch_id)
    for name, value in body.model_dump().items():
        setattr(batch, name, value)
    return _save_batch(db, batch, user, Event.BATCH_CHANGED)


@router.delete("/batches/{batch_id}", status_code=204)
def delete_batch(batch_id: int, user: CurrentUser, db: Db) -> None:
    batch = _find_batch(db, batch_id)
    if db.scalar(select(Verification.verification_id).where(Verification.batch_id == batch_id)):
        raise ApiError(
            409, "batch_in_use", "Past checks matched this batch, so it cannot be deleted."
        )
    db.delete(batch)
    record(db, user, Event.BATCH_DELETED, batch_id=batch_id, medicine_id=batch.medicine_id)
    db.commit()


def _find_medicine(db: Session, medicine_id: int) -> Medicine:
    medicine = db.get(Medicine, medicine_id)
    if medicine is None:
        raise ApiError(404, "medicine_not_found", "There is no such medicine.")
    return medicine


def _find_batch(db: Session, batch_id: int) -> MedicineBatch:
    batch = db.get(MedicineBatch, batch_id)
    if batch is None:
        raise ApiError(404, "batch_not_found", "There is no such batch.")
    return batch


def _refuse_duplicate(
    db: Session, medicine_id: int, number: str, except_id: int | None = None
) -> None:
    """Punctuation is ignored when a package is checked, so SMP-2401A and SMP2401A are the same."""
    query = select(MedicineBatch).where(MedicineBatch.medicine_id == medicine_id)
    for batch in db.scalars(query):
        if batch.batch_id != except_id and normalize_batch(batch.batch_number) == normalize_batch(
            number
        ):
            raise _duplicate()


def _save_batch(db: Session, batch: MedicineBatch, user: User, event: Event) -> MedicineBatch:
    try:
        db.flush()
        record(db, user, event, batch_id=batch.batch_id, medicine_id=batch.medicine_id)
        db.commit()
    except IntegrityError:  # someone else added the same batch a moment ago
        db.rollback()
        raise _duplicate() from None
    db.refresh(batch)
    return batch


def _duplicate() -> ApiError:
    return ApiError(409, "duplicate_batch", "This medicine already has that batch number.")


def _with_count(db: Session, medicine: Medicine) -> dict:
    count = select(func.count()).where(MedicineBatch.medicine_id == medicine.medicine_id)
    return {
        **{column.name: getattr(medicine, column.name) for column in Medicine.__table__.columns},
        "manufacturer": medicine.manufacturer,
        "ingredients": medicine.ingredients,
        "source_name": medicine.source.name if medicine.source else None,
        "is_demo": medicine.is_demo,
        "comparable": medicine.formulation_key is not None,
        "batch_count": db.scalar(count),
    }
