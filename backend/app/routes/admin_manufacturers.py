"""Reference data: the companies that make the medicines. Mounted under /admin."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.database.connection import get_db
from app.database.models import Manufacturer, Medicine
from app.errors import ApiError
from app.schemas.core import ManufacturerList, ManufacturerOut, ManufacturerRequest
from app.services.audit import Event, record

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]


@router.get("/manufacturers", response_model=ManufacturerList)
def list_manufacturers(
    db: Db,
    q: Annotated[str | None, Query(max_length=100, description="Name or country")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    query = select(Manufacturer)
    if q and q.strip():
        text = q.strip()
        query = query.where(
            Manufacturer.name.icontains(text, autoescape=True)
            | Manufacturer.country.icontains(text, autoescape=True)
        )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    found = db.scalars(query.order_by(Manufacturer.name).limit(limit).offset(offset)).all()
    return {"total": total, "items": [_with_count(db, maker) for maker in found]}


@router.post("/manufacturers", status_code=201, response_model=ManufacturerOut)
def add_manufacturer(body: ManufacturerRequest, user: CurrentUser, db: Db) -> dict:
    if by_name(db, body.name):
        raise _duplicate()
    maker = Manufacturer(**body.model_dump())
    db.add(maker)
    _flush(db)
    record(db, user, Event.MANUFACTURER_ADDED, manufacturer_id=maker.manufacturer_id)
    db.commit()
    return _with_count(db, maker)


@router.patch("/manufacturers/{manufacturer_id}", response_model=ManufacturerOut)
def change_manufacturer(
    manufacturer_id: int, body: ManufacturerRequest, user: CurrentUser, db: Db
) -> dict:
    """The new name applies to all medicines of this company."""
    maker = _find(db, manufacturer_id)
    same = by_name(db, body.name)
    if same and same is not maker:
        raise _duplicate()
    maker.name, maker.country, maker.address = body.name, body.country, body.address
    _flush(db)
    record(db, user, Event.MANUFACTURER_CHANGED, manufacturer_id=manufacturer_id)
    db.commit()
    return _with_count(db, maker)


@router.delete("/manufacturers/{manufacturer_id}", status_code=204)
def delete_manufacturer(manufacturer_id: int, user: CurrentUser, db: Db) -> None:
    maker = _find(db, manufacturer_id)
    if _medicine_count(db, manufacturer_id):
        raise ApiError(409, "has_medicines", "Delete this company's medicines first.")
    db.delete(maker)
    record(db, user, Event.MANUFACTURER_DELETED, manufacturer_id=manufacturer_id)
    db.commit()


def by_name(db: Session, name: str) -> Manufacturer | None:
    return db.scalar(select(Manufacturer).where(func.lower(Manufacturer.name) == name.lower()))


def find_or_add(db: Session, name: str) -> Manufacturer:
    """The caller commits."""
    maker = by_name(db, name)
    if maker is None:
        maker = Manufacturer(name=name)
        db.add(maker)
        _flush(db)
    return maker


def _flush(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError:  # someone else added the same company a moment ago
        db.rollback()
        raise _duplicate() from None


def _find(db: Session, manufacturer_id: int) -> Manufacturer:
    maker = db.get(Manufacturer, manufacturer_id)
    if maker is None:
        raise ApiError(404, "manufacturer_not_found", "There is no such manufacturer.")
    return maker


def _duplicate() -> ApiError:
    return ApiError(409, "duplicate_manufacturer", "There is already a manufacturer of that name.")


def _medicine_count(db: Session, manufacturer_id: int) -> int:
    return db.scalar(select(func.count()).where(Medicine.manufacturer_id == manufacturer_id))


def _with_count(db: Session, maker: Manufacturer) -> dict:
    return {
        "manufacturer_id": maker.manufacturer_id,
        "name": maker.name,
        "country": maker.country,
        "address": maker.address,
        "medicine_count": _medicine_count(db, maker.manufacturer_id),
    }
