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
    PROFILE_CHANGED = "profile_changed"
    PASSWORD_CHANGED = "password_changed"  # noqa: S105 (a name, not a password)
    USER_CREATED = "user_created"
    USER_ROLE_CHANGED = "user_role_changed"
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


def record(db: Session, actor: User | None, event: Event, **data: str | int | None) -> None:
    """The caller commits, so an event without its change, or the reverse, cannot exist."""
    db.add(
        AuditEvent(
            actor_user_id=actor.user_id if actor else None,
            event_type=event.value,
            event_data=data or None,
        )
    )
