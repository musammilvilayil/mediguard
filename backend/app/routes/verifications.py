import json
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Path, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser, require_roles
from app.config import Settings, get_settings
from app.database.connection import get_db
from app.database.models import (
    FlaggedReport,
    Role,
    User,
    Verification,
    VerificationDetail,
    VerificationStatus,
)
from app.database.schemas import CheckProgress, VerificationList, VerificationOut
from app.errors import ApiError
from app.services import progress
from app.services.access import DETAIL_ROLES, find_permitted, visible_verifications
from app.services.classifier import SCORE_MEANING
from app.services.export import to_csv, to_pdf
from app.services.limits import Limits, get_limits
from app.services.retention import clear_date, is_cleared
from app.services.statistics import conflicting_fields
from app.services.storage import MEDIA_TYPES, find_image, small_copy
from app.services.verification import run_verification

router = APIRouter(prefix="/verifications", tags=["verifications"])
Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]
Uploader = Annotated[User, Depends(require_roles(*Role))]


KEY = r"^[A-Za-z0-9-]{16,64}$"
CheckKey = Annotated[str | None, Header(alias="X-Check-Key", pattern=KEY)]


class HistoryFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: Literal["mine", "suspicious", "all"] = "mine"
    status: VerificationStatus | None = None
    q: str | None = Field(default=None, max_length=100, description="Medicine name or batch number")
    date_from: date | None = None
    date_to: date | None = None
    flagged: bool | None = None

    def apply(self, user: User) -> Select[tuple[Verification]]:
        query = visible_verifications(user, self.scope).join(Verification.details)
        if self.status:
            query = query.where(Verification.verification_status == self.status)
        if self.q and self.q.strip():
            text = self.q.strip()
            query = query.where(
                or_(
                    VerificationDetail.ocr_medicine_name.icontains(text, autoescape=True),
                    VerificationDetail.ocr_batch_number.icontains(text, autoescape=True),
                )
            )
        if self.date_from:
            query = query.where(
                Verification.verification_date >= datetime.combine(self.date_from, time.min)
            )
        if self.date_to:
            after = datetime.combine(self.date_to, time.min) + timedelta(days=1)
            query = query.where(Verification.verification_date < after)
        if self.flagged is not None:
            has_report = (
                select(FlaggedReport.report_id)
                .where(FlaggedReport.verification_id == Verification.verification_id)
                .exists()
            )
            query = query.where(has_report if self.flagged else ~has_report)
        return query


Filter = Annotated[HistoryFilter, Depends()]


@router.post("", status_code=201, response_model=VerificationOut)
def create_verification(
    image: UploadFile,
    user: Uploader,
    db: Db,
    settings: Config,
    limits: Annotated[Limits, Depends(get_limits)],
    check_key: CheckKey = None,
) -> dict:
    """Upload one JPEG or PNG photo of a medicine package and check it.

    Send any random X-Check-Key, and /progress/{key} tells how far this check is.
    """
    limits.before_check(user.user_id)
    data = image.file.read(settings.max_upload_bytes + 1)
    if check_key is None:
        return _full(db, run_verification(db, user, data, settings), user)
    user_id = user.user_id
    progress.set_step(user_id, check_key, "waiting")
    try:
        verification = run_verification(
            db, user, data, settings, lambda step: progress.set_step(user_id, check_key, step)
        )
        return _full(db, verification, user)
    finally:
        progress.clear(user_id, check_key)


@router.get("/progress/{check_key}", response_model=CheckProgress)
def check_progress(check_key: Annotated[str, Path(pattern=KEY)], user: CurrentUser) -> dict:
    """The step one of your own running checks has reached, or null if none is running."""
    return {"step": progress.get_step(user.user_id, check_key)}


# Declared before /{verification_id}, or "history" would be read as an id.
@router.get("/history", response_model=VerificationList)
def history(
    user: CurrentUser,
    db: Db,
    filters: Filter,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """Newest first. Staff can also ask for everyone's suspicious checks, and admins for all."""
    query = filters.apply(user)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    newest = Verification.verification_date.desc(), Verification.verification_id.desc()
    found = db.scalars(query.order_by(*newest).limit(limit).offset(offset)).all()
    flagged = set(
        db.scalars(
            select(FlaggedReport.verification_id).where(
                FlaggedReport.verification_id.in_([v.verification_id for v in found])
            )
        )
    )
    return {
        "total": total,
        "items": [
            _brief(item)
            | {
                "flagged": item.verification_id in flagged,
                "conflicts": conflicting_fields(item.details.ai_analysis),
            }
            for item in found
        ],
    }


@router.get("/export", response_class=Response)
def export_history(
    user: CurrentUser, db: Db, filters: Filter, format: Literal["csv", "pdf"] = "csv"
) -> Response:
    """The same checks as /history, as a file. The newest 5,000 at most."""
    query = filters.apply(user).order_by(Verification.verification_id.desc()).limit(5000)
    items = db.scalars(query).all()
    content, kind = (
        (to_csv(items), "text/csv") if format == "csv" else (to_pdf(items), "application/pdf")
    )
    return Response(
        content,
        media_type=kind,
        headers={
            "Content-Disposition": f'attachment; filename="mediguard-history.{format}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/{verification_id}", response_model=VerificationOut)
def get_verification(verification_id: int, user: CurrentUser, db: Db) -> dict:
    return _full(db, find_permitted(db, user, verification_id), user)


@router.get("/{verification_id}/image", response_class=FileResponse)
def get_verification_image(
    verification_id: int, user: CurrentUser, db: Db, settings: Config, small: bool = False
) -> Response:
    """The only way to read a stored photo. `small` gives a preview for lists."""
    path = find_image(find_permitted(db, user, verification_id).image_path, settings)
    if path is None:
        raise ApiError(404, "image_not_found", "The photo for this check is no longer stored.")
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    if small:
        return Response(small_copy(path), media_type="image/jpeg", headers=headers)
    return FileResponse(path, media_type=MEDIA_TYPES[path.suffix], headers=headers)


def _brief(verification: Verification) -> dict:
    details = verification.details
    return {
        "verification_id": verification.verification_id,
        "verification_status": verification.verification_status,
        "verification_date": verification.verification_date,
        "ocr_medicine_name": details.ocr_medicine_name,
        "ocr_batch_number": details.ocr_batch_number,
        "ocr_manufacturing_date": details.ocr_manufacturing_date,
        "ocr_expiry_date": details.ocr_expiry_date,
        "cleared": is_cleared(verification),
    }


def _full(db: Session, verification: Verification, viewer: User) -> dict:
    details = verification.details
    analysis = json.loads(details.ai_analysis)
    reports = db.scalars(
        select(FlaggedReport)
        .where(FlaggedReport.verification_id == verification.verification_id)
        .order_by(FlaggedReport.report_id)
    ).all()
    response = {
        **_brief(verification),
        "image_url": f"/api/verifications/{verification.verification_id}/image",
        "clear_date": clear_date(verification, get_settings()),
        "is_owner": verification.user_id == viewer.user_id,
        "explanation": analysis["explanation"],
        "warnings": analysis["warnings"],
        "steps": analysis["steps"],
        "quality": analysis["quality"],
        "fields": analysis["fields"],
        "yolo_detected": details.yolo_detected,
        "cnn_score": details.cnn_score,
        "cnn_available": analysis["cnn"]["available"],
        "cnn_meaning": SCORE_MEANING,
        "database_match": details.database_match,
        # People see their own reports; staff and admins see every report on this check.
        "reports": [
            report
            for report in reports
            if viewer.role is not Role.CONSUMER or report.reported_by == viewer.user_id
        ],
    }
    if viewer.role in DETAIL_ROLES:
        response["analysis"] = {
            name: analysis[name] for name in ("reason", "detection", "ocr", "cnn", "timings_ms")
        }
    return response
