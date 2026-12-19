"""Short-lived signed access tokens (JWT)."""

from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_settings
from app.database.models import User

ALGORITHM = "HS256"
ISSUER = "mediguard"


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


def read_user_id(token: str) -> int | None:
    """The signed-in user's id, or None if the token is expired, altered or malformed."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "sub", "iss"]},
        )
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
