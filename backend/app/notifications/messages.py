"""Messages that people see in the application. The caller commits, together with the change."""

from sqlalchemy.orm import Session

from app.models import Notification, User


def notify(
    db: Session, user_id: int, kind: str, title: str, message: str, link: str | None = None
) -> None:
    db.add(Notification(user_id=user_id, kind=kind, title=title, message=message, link=link))


def notify_about_approval(db: Session, user: User, approved: bool) -> None:
    if approved:
        notify(
            db,
            user.user_id,
            "account_approved",
            "Your account is approved",
            "Suspicious packages that people send in now come to you for review.",
            "/reviews",
        )
    else:
        notify(
            db,
            user.user_id,
            "account_rejected",
            "Your account was not approved",
            "You can still use everything that needs no account. Ask an admin for the reason.",
        )
