"""Who may see which verification. Every route that reads one goes through here."""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import Visitor
from app.database.models import ExpertReviewRequest, Role, User, Verification, VerificationStatus
from app.errors import ApiError

# Roles that see the detailed analysis: the lines read, the detection and the timings.
DETAIL_ROLES = (Role.HEALTHCARE_PROFESSIONAL, Role.ADMIN)


def can_view(db: Session, visitor: Visitor, verification: Verification) -> bool:
    """Owners see their own, admins see all, professionals see the ones they have to review."""
    return (
        visitor.owns(verification)
        or visitor.role is Role.ADMIN
        or (
            visitor.role is Role.HEALTHCARE_PROFESSIONAL
            and is_assigned(db, visitor.user, verification.verification_id)
        )
    )


def is_assigned(db: Session, professional: User, verification_id: int) -> bool:
    return bool(
        db.scalar(
            select(ExpertReviewRequest.request_id).where(
                ExpertReviewRequest.verification_id == verification_id,
                ExpertReviewRequest.professional_id == professional.user_id,
            )
        )
    )


def find_permitted(db: Session, visitor: Visitor, verification_id: int) -> Verification:
    """A check that is not yours gets the same answer as a missing one, so ids cannot be probed."""
    verification = db.get(Verification, verification_id)
    if verification is None or not can_view(db, visitor, verification):
        raise ApiError(404, "verification_not_found", "There is no such check in your account.")
    return verification


def visible_verifications(user: User, scope: str) -> Select[tuple[Verification]]:
    """scope: "mine", or for admins "suspicious" and "all"."""
    query = select(Verification).options(joinedload(Verification.details))
    if scope == "mine":
        return query.where(Verification.user_id == user.user_id)
    if user.role is not Role.ADMIN:
        raise ApiError(403, "role_not_allowed", "Your account cannot see these checks.")
    if scope == "suspicious":
        return query.where(Verification.verification_status == VerificationStatus.SUSPICIOUS)
    return query
