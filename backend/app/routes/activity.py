from datetime import date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.connection import get_db
from app.database.models import AuditEvent, Role, User
from app.schemas.core import AuditEventList
from app.services.audit import Event

router = APIRouter(tags=["activity"])


@router.get(
    "/activity",
    response_model=AuditEventList,
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def activity(
    db: Annotated[Session, Depends(get_db)],
    event_type: Event | None = None,
    actor: Annotated[str | None, Query(max_length=100, description="Name or email")] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """Who signed in and who changed what, newest first. For admins only. Days are UTC."""
    query = select(AuditEvent, User.full_name).outerjoin(
        User, User.user_id == AuditEvent.actor_user_id
    )
    if event_type:
        query = query.where(AuditEvent.event_type == event_type.value)
    else:  # counted for the statistics, and far more than everything else together
        query = query.where(AuditEvent.event_type != Event.MEDICINES_SEARCHED.value)
    if actor and actor.strip():
        text = actor.strip()
        query = query.where(
            User.full_name.icontains(text, autoescape=True)
            | User.email.icontains(text, autoescape=True)
        )
    if date_from:
        query = query.where(AuditEvent.created_at >= datetime.combine(date_from, time.min))
    if date_to:
        after = datetime.combine(date_to, time.min) + timedelta(days=1)
        query = query.where(AuditEvent.created_at < after)
    newest = query.order_by(AuditEvent.event_id.desc()).limit(limit).offset(offset)
    return {
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "items": [
            {
                "event_id": event.event_id,
                "event_type": event.event_type,
                "event_data": event.event_data,
                "created_at": event.created_at,
                "actor_user_id": event.actor_user_id,
                "actor_name": name,
            }
            for event, name in db.execute(newest)
        ],
    }
