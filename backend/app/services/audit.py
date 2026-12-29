"""The activity log that admins can read. An event is saved together with the change itself.

Events name people and records by number. They never hold passwords, photos, or text that was
read from a package or typed into a search.
"""

from enum import StrEnum

from sqlalchemy.orm import Session

from app.database.models import AuditEvent, User


class Event(StrEnum):
    SIGNED_IN = "signed_in"
    SIGN_IN_FAILED = "sign_in_failed"
    REGISTERED = "registered"
    PROFESSIONAL_APPLIED = "professional_applied"
    PROFESSIONAL_APPROVED = "professional_approved"
    PROFESSIONAL_REJECTED = "professional_rejected"
    PROFILE_CHANGED = "profile_changed"
    PASSWORD_CHANGED = "password_changed"  # noqa: S105 (a name, not a password)
    USER_CREATED = "user_created"
    USER_ROLE_CHANGED = "user_role_changed"
    USER_CHANGED = "user_changed"
    USER_ENABLED = "user_enabled"
    USER_DISABLED = "user_disabled"
    MANUFACTURER_ADDED = "manufacturer_added"
    MANUFACTURER_CHANGED = "manufacturer_changed"
    MANUFACTURER_DELETED = "manufacturer_deleted"
    MEDICINE_ADDED = "medicine_added"
    MEDICINE_CHANGED = "medicine_changed"
    MEDICINE_DELETED = "medicine_deleted"
    BATCH_ADDED = "batch_added"
    BATCH_CHANGED = "batch_changed"
    BATCH_DELETED = "batch_deleted"
    REPORT_REVIEWED = "report_reviewed"
    NOTES_CHANGED = "notes_changed"
    HISTORY_EXPORTED = "history_exported"
    OLD_CHECKS_CLEARED = "old_checks_cleared"
    DATA_IMPORTED = "data_imported"
    RECORD_ADDED = "record_added"
    RECORD_CHANGED = "record_changed"
    RECORD_DELETED = "record_deleted"
    MEDICINES_SEARCHED = "medicines_searched"
    CODE_REPORTED = "code_reported"
    CODE_REVIEWED = "code_reviewed"
    REVIEW_REQUESTED = "review_requested"
    REVIEW_ASSIGNED = "review_assigned"
    REVIEW_STARTED = "review_started"
    REVIEW_ANSWERED = "review_answered"
    REVIEW_CLOSED = "review_closed"


def record(db: Session, actor: User | None, event: Event, **data: str | int | None) -> None:
    """The caller commits, so an event without its change, or the reverse, cannot exist."""
    db.add(
        AuditEvent(
            actor_user_id=actor.user_id if actor else None,
            event_type=event.value,
            event_data=data or None,
        )
    )
