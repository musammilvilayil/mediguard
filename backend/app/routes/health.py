from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.connection import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """Answers 503 through the shared error handler when the database is down."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}
