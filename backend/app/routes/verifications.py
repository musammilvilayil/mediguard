import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, Header, Path, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.auth.dependencies import AnyVisitor, CurrentUser, Visitor, require_roles
from app.auth.tokens import create_check_pass
from app.config import Settings, get_settings
from app.database.connection import get_db
from app.database.models import (
    ExpertReviewRequest,
    FindingKind,
    FlaggedReport,
    MedicineBatch,
    Role,
    User,
    Verification,
    VerificationDetail,
    VerificationStatus,
)
from app.errors import ApiError
from app.schemas.core import (
    CheckProgress,
    ExternalOut,
    NotesRequest,
    PreviewOut,
    VerificationList,
    VerificationOut,
)
from app.services import external, progress
from app.services.access import DETAIL_ROLES, find_permitted, visible_verifications
from app.services.audit import Event, record
from app.services.classifier import SCORE_MEANING
from app.services.decision import recommendation
from app.services.export import to_csv, to_pdf
from app.services.findings import CONFIDENCE_MEANING
from app.services.headline import headline
from app.services.ingredients import about_ingredients
from app.services.limits import Limits, get_limits
from app.services.parsing import FIELDS, DateField
from app.services.record import Evidence, corners, steps
from app.services.retention import clear_date, is_cleared
from app.services.statistics import conflicting_fields
from app.services.storage import MEDIA_TYPES, find_image, small_copy
from app.services.verification import preview_photo, run_verification

router = APIRouter(prefix="/verifications", tags=["verifications"])
Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]
Limited = Annotated[Limits, Depends(get_limits)]
Admin = Annotated[User, Depends(require_roles(Role.ADMIN))]

KEY = r"^[A-Za-z0-9-]{16,64}$"
CheckKey = Annotated[str | None, Header(alias="X-Check-Key", pattern=KEY)]


class HistoryFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: Literal["mine", "suspicious", "all"] = "mine"
    status: VerificationStatus | None = None
    q: str | None = Field(default=None, max_length=100, description="Name, batch number or maker")
    date_from: date | None = None
    date_to: date | None = None
    flagged: bool | None = None
    has_notes: bool | None = Field(default=None, description="For admins only")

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
                    VerificationDetail.ocr_manufacturer.icontains(text, autoescape=True),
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
        if self.has_notes is not None and user.role is Role.ADMIN:
            note = VerificationDetail.professional_notes
            query = query.where(note.is_not(None) if self.has_notes else note.is_(None))
        return query


Filter = Annotated[HistoryFilter, Depends()]


async def _typed_fields(
    request: Request,
    medicine_name: Annotated[str | None, Form(max_length=150)] = None,
    composition: Annotated[str | None, Form(max_length=150)] = None,
    batch_number: Annotated[str | None, Form(max_length=100)] = None,
    manufacturer: Annotated[str | None, Form(max_length=150)] = None,
    manufacturing_date: Annotated[
        str | None, Form(max_length=30, description="As printed, such as 03/2025")
    ] = None,
    expiry_date: Annotated[
        str | None, Form(max_length=30, description="As printed, such as 02/2028")
    ] = None,
) -> dict[str, str]:
    """Leave a detail out, and the app uses what it reads itself. Send an empty one if the
    package does not say it."""
    given = {
        "medicine_name": medicine_name,
        "composition": composition,
        "batch_number": batch_number,
        "manufacturer": manufacturer,
        "manufacturing_date": manufacturing_date,
        "expiry_date": expiry_date,
    }
    # FastAPI hands over None for an empty field too, as if it had been left out.
    sent = await request.form()
    return {name: value or "" for name, value in given.items() if name in sent}


@contextmanager
def _reported(visitor: Visitor, key: str | None) -> Iterator[Callable[[str], None]]:
    """Makes the steps of this request available at /progress/{key}."""
    if key is None:
        yield lambda _step: None
        return
    user_id = visitor.user.user_id if visitor.user else None
    progress.set_step(user_id, key, "waiting")
    try:
        yield lambda step: progress.set_step(user_id, key, step)
    finally:
        progress.clear(user_id, key)


@router.post("/preview", response_model=PreviewOut)
def preview(
    image: UploadFile,
    request: Request,
    visitor: AnyVisitor,
    db: Db,
    settings: Config,
    limits: Limited,
    check_key: CheckKey = None,
) -> dict:
    """Reads a photo so that the form can be filled in. Nothing is saved. No account needed."""
    limits.before_check(request, visitor.user, "preview")
    data = image.file.read(settings.max_upload_bytes + 1)
    with _reported(visitor, check_key) as report:
        return _preview(preview_photo(db, data, settings, report))


@router.post("", status_code=201, response_model=VerificationOut)
def create_verification(
    image: UploadFile,
    request: Request,
    visitor: AnyVisitor,
    db: Db,
    settings: Config,
    limits: Limited,
    typed: Annotated[dict[str, str], Depends(_typed_fields)],
    check_key: CheckKey = None,
) -> dict:
    """Check one JPEG or PNG photo of a medicine package and save the result.

    Works without an account. The answer then has an access_pass, which opens this check for a
    day. Details sent with the photo replace what the app read, and are marked as changed.
    Send any random X-Check-Key, and /progress/{key} tells how far this check is.
    """
    limits.before_check(request, visitor.user)
    data = image.file.read(settings.max_upload_bytes + 1)
    with _reported(visitor, check_key) as report:
        verification = run_verification(db, visitor.user, data, settings, report, typed)
    if visitor.user:
        return full_verification(db, verification, visitor)
    number = verification.verification_id
    return full_verification(db, verification, Visitor(None, number)) | {
        "access_pass": create_check_pass(number)
    }


@router.get("/progress/{check_key}", response_model=CheckProgress)
def check_progress(check_key: Annotated[str, Path(pattern=KEY)], visitor: AnyVisitor) -> dict:
    """The step one of your own running checks has reached, or null if none is running."""
    user_id = visitor.user.user_id if visitor.user else None
    return {"step": progress.get_step(user_id, check_key)}


# Declared before /{verification_id}, or "history" would be read as an id.
@router.get("/history", response_model=VerificationList)
def history(
    user: CurrentUser,
    db: Db,
    filters: Filter,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """Newest first. Admins can also ask for everyone's."""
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
                "has_notes": user.role is Role.ADMIN
                and item.details.professional_notes is not None,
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
    record(db, user, Event.HISTORY_EXPORTED, format=format, scope=filters.scope, count=len(items))
    db.commit()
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
def get_verification(verification_id: int, visitor: AnyVisitor, db: Db) -> dict:
    """Without an account: send the check's access_pass as X-Check-Pass."""
    return full_verification(db, find_permitted(db, visitor, verification_id), visitor)


@router.patch("/{verification_id}/notes", response_model=VerificationOut)
def change_notes(
    verification_id: int, body: NotesRequest, user: Admin, visitor: AnyVisitor, db: Db
) -> dict:
    """A note for other admins. Consumers do not see it, and the result does not change."""
    verification = find_permitted(db, visitor, verification_id)
    details = verification.details
    details.professional_notes = body.professional_notes or None
    details.notes_by = user.user_id
    details.notes_at = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    record(db, user, Event.NOTES_CHANGED, verification_id=verification_id)
    db.commit()
    return full_verification(db, verification, visitor)


@router.get("/{verification_id}/external", response_model=ExternalOut)
def external_reference(
    verification_id: int,
    request: Request,
    visitor: AnyVisitor,
    db: Db,
    settings: Config,
    limits: Limited,
) -> dict:
    """Background reading about the medicine name. Only the name and strength are sent out."""
    details = find_permitted(db, visitor, verification_id).details
    name, strength = details.ocr_medicine_name, details.ocr_composition
    if not settings.gemini_api_key or not name:
        return external.answer("nothing_found" if settings.gemini_api_key else "not_configured")
    limits.before_check(request, visitor.user, "lookup")
    db.commit()  # gives the connection back during the slow part
    return external.look_up(name, strength, settings)


@router.get("/{verification_id}/image", response_class=FileResponse)
def get_verification_image(
    verification_id: int, visitor: AnyVisitor, db: Db, settings: Config, small: bool = False
) -> Response:
    """The only way to read a stored photo. `small` gives a preview for lists."""
    path = find_image(find_permitted(db, visitor, verification_id).image_path, settings)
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
        "finding": headline(json.loads(details.ai_analysis))["title"],
        "actor_role": verification.actor_role,
        "confidence": details.confidence,
    }


def _preview(evidence: Evidence) -> dict:
    text, qr, opinion = evidence.text, evidence.qr, evidence.opinion

    def shown(name: str) -> dict | None:
        found = getattr(text, name) if text else None
        if found is None:
            return None
        as_printed = isinstance(found, DateField) or name == "batch_number"
        return {
            "value": found.raw if as_printed else found.value,
            "confidence": round(found.confidence, 3),
            "source": found.source,
            "labelled": found.labelled,
            "area": corners(found.area, evidence.size),
        }

    problem = None
    if not evidence.quality.usable:
        problem = " ".join(issue.message for issue in evidence.quality.issues)
    elif text is None:
        problem = "No medicine package was found in the photo."
    return {
        "quality": evidence.quality.to_dict(),
        "steps": steps(evidence),
        "fields": {name: shown(name) for name in FIELDS},
        "text_lines": len(text.lines) if text else 0,
        "text_confidence": text.mean_confidence if text else None,
        "qr": {"found": qr.found, "payload": qr.payload, "batch": qr.batch},
        "opinion": asdict(opinion),
        "explanation": problem,
    }


def full_verification(db: Session, verification: Verification, viewer: Visitor) -> dict:
    details = verification.details
    analysis = json.loads(details.ai_analysis)
    # Checks from before the addendum have no findings and fewer parts in their analysis.
    expired = analysis.get("expired", False)
    reports = db.scalars(
        select(FlaggedReport)
        .where(FlaggedReport.verification_id == verification.verification_id)
        .order_by(FlaggedReport.report_id)
    ).all()
    response = {
        **_brief(verification),
        "image_url": f"/api/verifications/{verification.verification_id}/image",
        "clear_date": clear_date(db, verification, get_settings()),
        "is_owner": viewer.owns(verification),
        "explanation": analysis["explanation"],
        "next_step": headline(analysis)["next_step"],
        "ingredients": about_ingredients(db, analysis.get("ingredients", [])),
        "recommendation": recommendation(verification.verification_status, expired=expired),
        "confidence_meaning": CONFIDENCE_MEANING,
        "expired": expired,
        "issues": _descriptions(details, FindingKind.ISSUE),
        "evidence": _descriptions(details, FindingKind.EVIDENCE),
        "warnings": analysis["warnings"],
        "steps": analysis["steps"],
        "quality": analysis["quality"],
        "fields": analysis["fields"],
        "other_fields": analysis.get("other_fields", []),
        "fields_edited_by_user": details.fields_edited_by_user or {},
        "record": _matched_batch(db, verification),
        "qr": {"payload": details.qr_payload, **analysis.get("qr", {})},
        "opinion": analysis.get("opinion", {}),
        "visual": analysis.get("visual", {}),
        "models": analysis.get("models", {}),
        "yolo_detected": details.yolo_detected,
        "cnn_score": details.cnn_score,
        "cnn_available": analysis["cnn"]["available"],
        "cnn_meaning": SCORE_MEANING,
        "database_match": details.database_match,
        "medicine_id": verification.medicine_id,
        "expert_review": db.scalar(
            select(ExpertReviewRequest).where(
                ExpertReviewRequest.verification_id == verification.verification_id
            )
        ),
        # People see their own reports; admins see every report on this check.
        "reports": [
            report
            for report in reports
            if viewer.role is Role.ADMIN
            or report.reported_by == (viewer.user.user_id if viewer.user else None)
        ],
    }
    if viewer.role is Role.ADMIN:
        writer = db.get(User, details.notes_by) if details.notes_by else None
        response |= {
            "professional_notes": details.professional_notes,
            "notes_by": writer.full_name if writer else None,
            "notes_at": details.notes_at,
        }
    if viewer.role in DETAIL_ROLES:
        response["analysis"] = {
            name: analysis[name] for name in ("reason", "detection", "ocr", "cnn", "timings_ms")
        }
    return response


def _descriptions(details: VerificationDetail, kind: FindingKind) -> list[str]:
    return [found.description for found in details.findings if found.kind == kind.value]


def _matched_batch(db: Session, verification: Verification) -> dict | None:
    batch = db.get(MedicineBatch, verification.batch_id) if verification.batch_id else None
    if batch is None:
        return None
    medicine = batch.medicine
    return {
        "medicine_name": medicine.medicine_name,
        "generic_name": medicine.generic_name,
        "strength": medicine.strength,
        "dosage_form": medicine.dosage_form,
        "manufacturer": medicine.maker.name,
        "country": medicine.maker.country,
        "batch_number": batch.batch_number,
        "manufacturing_date": batch.manufacturing_date,
        "expiry_date": batch.expiry_date,
    }
