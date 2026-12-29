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
from app.database.models import ApprovalStatus, Role, User
from app.errors import ApiError
from app.schemas.core import (
    LoginRequest,
    PasswordRequest,
    ProfessionalRequest,
    ProfileRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.audit import Event, record
from app.services.limits import Limits, get_limits

router = APIRouter(prefix="/auth", tags=["auth"])
Db = Annotated[Session, Depends(get_db)]
Limited = Annotated[Limits, Depends(get_limits)]


@router.post("/register", status_code=201, response_model=TokenResponse)
def register(body: RegisterRequest, request: Request, db: Db, limits: Limited) -> TokenResponse:
    """Creates a CONSUMER account and signs in with it, so that a request for an expert review
    can go on at once. Only an admin can give someone another role."""
    limits.before_registration(request)
    user = User(
        full_name=body.full_name,
        email=body.email,
        password_hash=hash_password(body.password),
        role=Role.CONSUMER,
        phone=body.phone,
    )
    return _signed_in(save_new_user(db, user, actor=user, event=Event.REGISTERED))


@router.post("/register/professional", status_code=201, response_model=TokenResponse)
def register_professional(
    body: ProfessionalRequest, request: Request, db: Db, limits: Limited
) -> TokenResponse:
    """An account for a healthcare professional. It can do what everybody can until an admin has
    approved it."""
    limits.before_registration(request)
    values = body.model_dump(exclude={"password"})
    user = User(
        **values,
        password_hash=hash_password(body.password),
        role=Role.HEALTHCARE_PROFESSIONAL,
        approval_status=ApprovalStatus.PENDING,
    )
    save_new_user(db, user, actor=user, event=Event.PROFESSIONAL_APPLIED)
    return _signed_in(user)


def _signed_in(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user),
        expires_in=get_settings().access_token_minutes * 60,
        user=UserOut.model_validate(user),
    )


def save_new_user(db: Session, user: User, *, actor: User, event: Event) -> User:
    db.add(user)
    try:
        db.flush()  # gives the new user a number for the log
        record(db, actor, event, user_id=user.user_id, role=user.role.value)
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
        # Also for an unknown email, or the time to answer would tell which ones exist.
        record(db, None, Event.SIGN_IN_FAILED, user_id=user.user_id if user else None)
        db.commit()
        raise ApiError(401, "wrong_credentials", "The email or password is not correct.")
    limits.after_sign_in(request, body.email)
    if not user.is_active:
        # Said only to somebody who knows the password.
        raise ApiError(403, "account_disabled", "This account is switched off. Ask an admin.")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    record(db, user, Event.SIGNED_IN)
    db.commit()
    return _signed_in(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def change_profile(body: ProfileRequest, user: CurrentUser, db: Db) -> User:
    user.full_name = body.full_name
    for name in ("phone", "designation", "organisation"):
        if name in body.model_fields_set and (name == "phone" or user.role is not Role.CONSUMER):
            setattr(user, name, getattr(body, name))
    record(db, user, Event.PROFILE_CHANGED)
    db.commit()
    db.refresh(user)
    return user


@router.post("/password", status_code=204)
def change_password(
    body: PasswordRequest, request: Request, user: CurrentUser, db: Db, limits: Limited
) -> None:
    """Needs the current password, so that an unlocked phone is not enough."""
    limits.before_sign_in(request, user.email)
    if not verify_password(body.current_password, user.password_hash):
        raise ApiError(403, "wrong_password", "The current password is not correct.")
    limits.after_sign_in(request, user.email)
    user.password_hash = hash_password(body.new_password)
    record(db, user, Event.PASSWORD_CHANGED)
    db.commit()
