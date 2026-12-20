"""Short-lived signed access tokens (JWT)."""

from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_settings
from app.database.models import User

ALGORITHM = "HS256"
ISSUER = "mediguard"
_CHECK = "check:"


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {
        "iss": ISSUER,
        "sub": str(user.user_id),
        "role": user.role.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def create_check_pass(verification_id: int) -> str:
    """Opens one check, for somebody who made it without an account."""
    settings = get_settings()
    claims = {
        "iss": ISSUER,
        "sub": f"{_CHECK}{verification_id}",
        "exp": datetime.now(UTC) + timedelta(hours=settings.check_pass_hours),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def read_user_id(token: str) -> int | None:
    """The signed-in user's id, or None if the token is expired, altered or malformed."""
    return _number(_subject(token))


def read_check_pass(token: str) -> int | None:
    """The number of the check that this pass opens. A sign-in token is not a pass."""
    subject = _subject(token)
    return _number(subject.removeprefix(_CHECK)) if subject.startswith(_CHECK) else None


def _number(text: str) -> int | None:
    return int(text) if text.isascii() and text.isdigit() else None


def _subject(token: str) -> str:
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "sub", "iss"]},
        )
        return str(claims["sub"])
    except jwt.InvalidTokenError:
        return ""
