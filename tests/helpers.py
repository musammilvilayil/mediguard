"""Shared by several test files."""

from app.auth.hashing import hash_password
from app.database.connection import get_engine
from app.database.models import Role, User
from sqlalchemy.orm import Session

PASSWORD = "a-long-test-password"
# Hashing is deliberately slow, so do it once for all test accounts.
_PASSWORD_HASH = hash_password(PASSWORD)


def add_user(role: Role = Role.CONSUMER, email: str | None = None) -> int:
    with Session(get_engine()) as session, session.begin():
        user = User(
            full_name="Test User",
            email=email or f"{role.value.lower()}@test.example",
            password_hash=_PASSWORD_HASH,
            role=role,
        )
        session.add(user)
        session.flush()
        return user.user_id


def sign_in(client, email: str, password: str = PASSWORD) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def headers_for(client, role: Role = Role.CONSUMER) -> dict[str, str]:
    add_user(role)
    return sign_in(client, f"{role.value.lower()}@test.example")
