from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.connection import get_db
from app.database.models import Role, User
from app.database.schemas import UserList

# The role check is on the router, so a new admin route cannot be added without it.
router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_roles(Role.ADMIN))]
)
Db = Annotated[Session, Depends(get_db)]


@router.get("/users", response_model=UserList)
def list_users(
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    users = db.scalars(select(User).order_by(User.user_id).limit(limit).offset(offset)).all()
    return {"total": db.scalar(select(func.count()).select_from(User)), "items": users}
