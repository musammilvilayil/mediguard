"""Who is calling, and whether their role allows it. Every protected route uses these."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.tokens import read_check_pass, read_user_id
from app.database.connection import get_db
from app.database.models import Role, User, Verification
from app.errors import ApiError

_bearer = HTTPBearer(auto_error=False, description="Paste the access_token from /api/auth/login")


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user_id = read_user_id(credentials.credentials) if credentials else None
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise ApiError(
            401,
            "not_signed_in",
            "Sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        # Applies at once, also to somebody who is signed in.
        raise ApiError(401, "account_disabled", "This account is switched off. Ask an admin.")
    return user


@dataclass(frozen=True)
class Visitor:
    """Anybody who uses the check: signed in, or without an account."""

    user: User | None
    # The check that this person made without an account, from the pass they got for it.
    own_check: int | None = None

    def owns(self, verification: Verification) -> bool:
        if verification.user_id is None:
            return verification.verification_id == self.own_check
        return self.user is not None and verification.user_id == self.user.user_id

    @property
    def role(self) -> Role:
        """What this person may do now. A professional whom no admin has approved yet may do what
        everybody may."""
        if self.user is None or (
            self.user.role is Role.HEALTHCARE_PROFESSIONAL and not self.user.is_approved
        ):
            return Role.CONSUMER
        return self.user.role


def get_visitor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
    check_pass: Annotated[str | None, Header(alias="X-Check-Pass", max_length=1000)] = None,
) -> Visitor:
    """Without a token: an anonymous visitor. With a bad one: an error, not silently anonymous."""
    return Visitor(
        user=get_current_user(credentials, db) if credentials else None,
        own_check=read_check_pass(check_pass) if check_pass else None,
    )


def require_roles(*allowed: Role) -> Callable[[User], User]:
    """Checks the role stored in the database, not the one in the token.

    An admin's change to someone's role therefore applies to their very next request.
    """

    def check(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in allowed:
            raise ApiError(403, "role_not_allowed", "Your account cannot do this.")
        if user.role is Role.HEALTHCARE_PROFESSIONAL and not user.is_approved:
            raise ApiError(403, "not_approved", "An admin has not approved your account yet.")
        return user

    return check


CurrentUser = Annotated[User, Depends(get_current_user)]
AnyVisitor = Annotated[Visitor, Depends(get_visitor)]
