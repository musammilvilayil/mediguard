from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.auth.hashing import hash_password, needs_rehash, verify_password
from app.auth.tokens import create_access_token
from app.config import get_settings
from app.database.connection import get_db
from app.database.models import Role, User
from app.database.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.errors import ApiError
from app.services.limits import Limits, get_limits

router = APIRouter(prefix="/auth", tags=["auth"])
Db = Annotated[Session, Depends(get_db)]
Limited = Annotated[Limits, Depends(get_limits)]


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: RegisterRequest, request: Request, db: Db, limits: Limited) -> User:
    """Creates a CONSUMER account. Only an admin can give someone another role."""
    limits.before_registration(request)
    user = User(
        full_name=body.full_name,
        email=body.email,
        password_hash=hash_password(body.password),
        role=Role.CONSUMER,
        phone=body.phone,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "email_taken", "An account with this email already exists.") from None
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Db, limits: Limited) -> TokenResponse:
    """After too many wrong passwords, signing in is paused for up to 15 minutes."""
    limits.before_sign_in(request, body.email)
    user = db.scalar(select(User).where(User.email == body.email))
    if not verify_password(body.password, user.password_hash if user else None):
        raise ApiError(401, "wrong_credentials", "The email or password is not correct.")
    limits.after_sign_in(request, body.email)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
        db.commit()
    return TokenResponse(
        access_token=create_access_token(user),
        expires_in=get_settings().access_token_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
