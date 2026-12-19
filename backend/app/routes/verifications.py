import json
from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser, require_roles
from app.config import Settings, get_settings
from app.database.connection import get_db
from app.database.models import Role, User, Verification, VerificationStatus
from app.database.schemas import VerificationOut
from app.errors import ApiError
from app.services.storage import MEDIA_TYPES, find_image
from app.services.verification import run_verification

router = APIRouter(prefix="/verifications", tags=["verifications"])
Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]
Uploader = Annotated[User, Depends(require_roles(*Role))]


@router.post("", status_code=201, response_model=VerificationOut)
def create_verification(image: UploadFile, user: Uploader, db: Db, settings: Config) -> dict:
    """Upload one JPEG or PNG photo of a medicine package."""
    data = image.file.read(settings.max_upload_bytes + 1)
    return _to_response(run_verification(db, user, data, settings))


@router.get("/{verification_id}", response_model=VerificationOut)
def get_verification(verification_id: int, user: CurrentUser, db: Db) -> dict:
    return _to_response(_find_permitted(db, user, verification_id))


@router.get("/{verification_id}/image", response_class=FileResponse)
def get_verification_image(
    verification_id: int, user: CurrentUser, db: Db, settings: Config
) -> FileResponse:
    """The only way to read a stored photo."""
    path = find_image(_find_permitted(db, user, verification_id).image_path, settings)
    if path is None:
        raise ApiError(404, "image_not_found", "The photo for this check is no longer stored.")
    return FileResponse(
        path,
        media_type=MEDIA_TYPES[path.suffix],
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


def _find_permitted(db: Session, user: User, verification_id: int) -> Verification:
    """Owners see their own, admins see all, pharmacists and clinicians see suspicious ones.

    "Not yours" and "does not exist" get the same answer, so ids cannot be probed.
    """
    verification = db.get(Verification, verification_id)
    if verification is not None and (
        verification.user_id == user.user_id
        or user.role is Role.ADMIN
        or (
            user.role in (Role.PHARMACIST, Role.HEALTHCARE_PROFESSIONAL)
            and verification.verification_status is VerificationStatus.SUSPICIOUS
        )
    ):
        return verification
    raise ApiError(404, "verification_not_found", "There is no such check in your account.")


def _to_response(verification: Verification) -> dict:
    details = verification.details
    analysis = json.loads(details.ai_analysis)
    return {
        "verification_id": verification.verification_id,
        "verification_status": verification.verification_status,
        "verification_date": verification.verification_date,
        "image_url": f"/api/verifications/{verification.verification_id}/image",
        "explanation": analysis["explanation"],
        "steps": analysis["steps"],
        "quality": analysis["quality"],
        "ocr_medicine_name": details.ocr_medicine_name,
        "ocr_batch_number": details.ocr_batch_number,
        "ocr_manufacturing_date": details.ocr_manufacturing_date,
        "ocr_expiry_date": details.ocr_expiry_date,
        "yolo_detected": details.yolo_detected,
        "cnn_score": details.cnn_score,
        "database_match": details.database_match,
    }
