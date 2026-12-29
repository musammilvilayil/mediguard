"""Medicine QR Scanner. For everybody; professionals see more and can report differences."""

from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Query, Request, UploadFile
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import AnyVisitor, Visitor, require_roles
from app.config import Settings, get_settings
from app.database.connection import get_db
from app.database.models import QrScan, Role, ScanReview, User
from app.errors import ApiError
from app.schemas.codes import ContentRequest, DiscrepancyRequest, ScanList, ScanOut, ScanRow
from app.services import codes, scanner
from app.services.audit import Event, record
from app.services.limits import Limits, get_limits
from app.services.medicines import find_medicine, profile
from app.services.uploads import prepare_upload

router = APIRouter(prefix="/qr", tags=["qr scanner"])
Db = Annotated[Session, Depends(get_db)]
Limited = Annotated[Limits, Depends(get_limits)]
STAFF = (Role.HEALTHCARE_PROFESSIONAL, Role.ADMIN)
Staff = Annotated[User, Depends(require_roles(*STAFF))]


@router.post("/scans/image", status_code=201, response_model=ScanOut)
def scan_image(
    image: UploadFile,
    request: Request,
    visitor: AnyVisitor,
    db: Db,
    limits: Limited,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    """Reads the QR or data matrix code in a photo. The photo is not kept."""
    limits.before_scan(request)
    data = image.file.read(settings.max_upload_bytes + 1)
    pixels: np.ndarray = prepare_upload(data, settings).pixels
    contents = scanner.read_codes(pixels)
    if not contents:
        raise ApiError(
            422,
            "no_code_found",
            "No QR or data matrix code was found in this photo. Go closer, hold still and keep "
            "the whole code in the picture.",
        )
    return _answer(db, visitor, scanner.best(contents))


@router.post("/scans", status_code=201, response_model=ScanOut)
def scan_content(
    body: ContentRequest, request: Request, visitor: AnyVisitor, db: Db, limits: Limited
) -> dict:
    """For a code that the camera scanner has already read."""
    limits.before_scan(request)
    return _answer(db, visitor, codes.decode(body.content))


def _answer(db: Session, visitor: Visitor, decoded: codes.Decoded) -> dict:
    scan = scanner.compare(db, decoded)
    saved = scanner.save(db, visitor.user, scan)
    db.commit()
    staff = visitor.role in STAFF
    medicine = profile(find_medicine(db, scan.medicine.medicine_id)) if scan.medicine else None
    return {
        "scan_id": saved.scan_id,
        "scan_status": scan.status,
        "reasons": scan.reasons,
        "warnings": scan.warnings,
        "note": scanner.NOTE,
        "decoded": scanner.shown(decoded),
        "medicine": medicine,
        "batch": scan.batch,
        "reference": _reference(db, scan, saved) if staff else None,
        "can_report": staff and saved.content is not None,
    }


def _reference(db: Session, scan: scanner.Scan, saved: QrScan) -> dict:
    code = scan.code
    same = select(func.count()).where(
        QrScan.gtin == saved.gtin,
        QrScan.batch_number == saved.batch_number,
        QrScan.serial_number == saved.serial_number,
        QrScan.scan_id != saved.scan_id,
    )
    return {
        "qr_id": code.qr_id if code else None,
        "code_note": code.note if code else None,
        "registered_batch": code.batch.batch_number if code and code.batch else None,
        "registered_serial": code.serial_number if code else None,
        "batch_reference": scan.batch.reference_code if scan.batch else None,
        "earlier_scans": db.scalar(same) if saved.gtin and saved.serial_number else 0,
    }


@router.get("/scans/mine", response_model=ScanList)
def my_scans(
    user: Staff,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """A professional's own scans and reports, newest first."""
    return scan_list(db, select(QrScan).where(QrScan.user_id == user.user_id), limit, offset)


@router.post("/scans/{scan_id}/report", response_model=ScanRow)
def report_discrepancy(scan_id: int, body: DiscrepancyRequest, user: Staff, db: Db) -> dict:
    """Tells the admins that a code does not fit its package."""
    scan = db.get(QrScan, scan_id)
    if scan is None or scan.user_id != user.user_id:
        raise ApiError(404, "scan_not_found", "There is no such scan in your account.")
    if scan.content is None:
        raise ApiError(409, "nothing_to_report", "This code is not about a medicine.")
    scan.discrepancy_note = body.discrepancy_note
    scan.reported_by = user.user_id
    scan.review_status = ScanReview.PENDING
    record(db, user, Event.CODE_REPORTED, scan_id=scan_id)
    db.commit()
    return scan_list(db, select(QrScan).where(QrScan.scan_id == scan_id), 1, 0)["items"][0]


def scan_list(db: Session, query: Select[tuple[QrScan]], limit: int, offset: int) -> dict:
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    newest = query.options(joinedload(QrScan.medicine)).order_by(QrScan.scan_id.desc())
    found = db.scalars(newest.limit(limit).offset(offset)).all()
    people = {scan.reported_by for scan in found if scan.reported_by}
    who = select(User.user_id, User.full_name).where(User.user_id.in_(people))
    names = dict(db.execute(who).all())
    same = (
        "scan_id scanned_at scan_status review_status content content_format gtin batch_number"
        " serial_number expiry_date discrepancy_note admin_remarks reviewed_at"
    )
    return {
        "total": total,
        "items": [
            {
                **{name: getattr(scan, name) for name in same.split()},
                "content": scanner.visible(scan.content) if scan.content else None,
                "medicine_name": scan.medicine.medicine_name if scan.medicine else None,
                "reasons": scan.reasons or [],
                "reported_by": names.get(scan.reported_by),
            }
            for scan in found
        ],
    }
