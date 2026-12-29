from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.database.connection import get_db
from app.database.models import Notification
from app.schemas.common import Strict
from app.schemas.reviews import NotificationList

router = APIRouter(prefix="/notifications", tags=["notifications"])
Db = Annotated[Session, Depends(get_db)]


class ReadRequest(Strict):
    """Without numbers: all of them."""

    notification_ids: list[int] | None = None


@router.get("", response_model=NotificationList)
def notifications(
    user: CurrentUser,
    db: Db,
    unread: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """Only your own, newest first."""
    own = Notification.user_id == user.user_id
    new = select(func.count()).where(own, Notification.is_read.is_(False))
    query = select(Notification).where(own)
    if unread:
        query = query.where(Notification.is_read.is_(False))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    newest = query.order_by(Notification.notification_id.desc()).limit(limit).offset(offset)
    return {"total": total, "unread": db.scalar(new), "items": db.scalars(newest).all()}


@router.post("/read", status_code=204)
def mark_as_read(body: ReadRequest, user: CurrentUser, db: Db) -> None:
    change = update(Notification).where(
        Notification.user_id == user.user_id, Notification.is_read.is_(False)
    )
    if body.notification_ids is not None:
        change = change.where(Notification.notification_id.in_(body.notification_ids))
    db.execute(
        change.values(is_read=True, read_at=datetime.now(UTC).replace(tzinfo=None, microsecond=0))
    )
    db.commit()
