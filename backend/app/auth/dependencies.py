"""Who is calling, and whether their role allows it. Every protected route uses these."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.tokens import read_user_id
from app.database.connection import get_db
from app.database.models import Role, User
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
    return user


def require_roles(*allowed: Role) -> Callable[[User], User]:
    """Checks the role stored in the database, not the one in the token.

    An admin's change to someone's role therefore applies to their very next request.
    """

    def check(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in allowed:
            raise ApiError(403, "role_not_allowed", "Your account cannot do this.")
        return user

    return check


CurrentUser = Annotated[User, Depends(get_current_user)]
