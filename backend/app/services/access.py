"""Who may see which verification. Every route that reads one goes through here."""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import Visitor
from app.database.models import Role, User, Verification, VerificationStatus
from app.errors import ApiError

CLINICAL_STAFF = (Role.PHARMACIST, Role.HEALTHCARE_PROFESSIONAL)
STAFF = (*CLINICAL_STAFF, Role.ADMIN)
# Roles that see the detailed analysis: the lines read, the detection and the timings.
DETAIL_ROLES = (Role.HEALTHCARE_PROFESSIONAL, Role.ADMIN)


def can_view(visitor: Visitor, verification: Verification) -> bool:
    """Owners see their own, admins see all, pharmacists and clinicians see suspicious ones."""
    return (
        visitor.owns(verification)
        or visitor.role is Role.ADMIN
        or (
            visitor.role in CLINICAL_STAFF
            and verification.verification_status is VerificationStatus.SUSPICIOUS
        )
    )


def find_permitted(db: Session, visitor: Visitor, verification_id: int) -> Verification:
    """A check that is not yours gets the same answer as a missing one, so ids cannot be probed."""
    verification = db.get(Verification, verification_id)
    if verification is None or not can_view(visitor, verification):
        raise ApiError(404, "verification_not_found", "There is no such check in your account.")
    return verification


def visible_verifications(user: User, scope: str) -> Select[tuple[Verification]]:
    """scope: "mine", "suspicious" (staff, everyone's suspicious checks) or "all" (admin)."""
    query = select(Verification).options(joinedload(Verification.details))
    if scope == "mine":
        return query.where(Verification.user_id == user.user_id)
    if scope == "suspicious" and user.role in STAFF:
        return query.where(Verification.verification_status == VerificationStatus.SUSPICIOUS)
    if scope == "all" and user.role is Role.ADMIN:
        return query
    raise ApiError(403, "role_not_allowed", "Your account cannot see these checks.")
