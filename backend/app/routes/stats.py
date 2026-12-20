from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.connection import get_db
from app.database.models import Role, User
from app.database.schemas import VerificationStats
from app.services.statistics import verification_statistics

router = APIRouter(tags=["statistics"])
_staff = require_roles(Role.PHARMACIST, Role.HEALTHCARE_PROFESSIONAL, Role.ADMIN)


@router.get("/stats", response_model=VerificationStats)
def stats(
    user: Annotated[User, Depends(_staff)],
    db: Annotated[Session, Depends(get_db)],
    days: Annotated[int, Query(ge=7, le=365)] = 30,
) -> dict:
    """Totals for pharmacists and healthcare professionals. No personal data."""
    return verification_statistics(db, days, user)
