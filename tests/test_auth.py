from datetime import UTC, datetime, timedelta

import jwt
import pytest
from app.config import Settings, get_settings
from app.database.connection import get_engine
from app.database.models import Role, User
from helpers import PASSWORD, add_user, headers_for, sign_in
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

NEW_USER = {"full_name": " Asha Rao ", "email": "Asha@Test.example", "password": PASSWORD}


def _token(**changes) -> str:
    now = datetime.now(UTC)
    claims = {"iss": "mediguard", "sub": "1", "role": "ADMIN", "exp": now + timedelta(minutes=5)}
    claims.update(changes)
    claims = {name: value for name, value in claims.items() if value is not None}
    return jwt.encode(claims, get_settings().jwt_secret.get_secret_value(), algorithm="HS256")


def _me(client, token: str):
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_register_then_sign_in(client):
    created = client.post("/api/auth/register", json=NEW_USER)
    assert created.status_code == 201
    assert created.json()["user"]["role"] == "CONSUMER"
    assert created.json()["user"]["full_name"] == "Asha Rao"
    assert "password" not in created.text
    # Registering signs in, so that what somebody was doing can go on.
    token = {"Authorization": f"Bearer {created.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=token).status_code == 200

    me = client.get("/api/auth/me", headers=sign_in(client, "ASHA@test.example"))
    assert me.json()["email"] == "asha@test.example"
    assert me.json()["created_at"].endswith("Z")


PROFESSIONAL = {
    "designation": "Clinical pharmacologist",
    "organisation": "Test Hospital",
    "registration_number": "TEST-1",
}


def test_a_professional_can_review_only_after_an_admin_approved_the_account(client):
    body = client.post("/api/auth/register/professional", json=NEW_USER | PROFESSIONAL).json()
    user = body["user"]
    assert (user["role"], user["approval_status"]) == ("HEALTHCARE_PROFESSIONAL", "PENDING")
    theirs = {"Authorization": f"Bearer {body['access_token']}"}
    waiting = client.get("/api/expert-reviews/assigned", headers=theirs)
    assert (waiting.status_code, waiting.json()["code"]) == (403, "not_approved")

    admin = headers_for(client, Role.ADMIN)
    url = f"/api/admin/users/{user['user_id']}"
    assert client.patch(url, json={"approval_status": "APPROVED"}, headers=admin).status_code == 200
    assert client.get("/api/expert-reviews/assigned", headers=theirs).status_code == 200
    kinds = [n["kind"] for n in client.get("/api/notifications", headers=theirs).json()["items"]]
    assert kinds == ["account_approved"]


def test_a_professional_registration_needs_its_details(client):
    for name in PROFESSIONAL:
        body = NEW_USER | PROFESSIONAL
        del body[name]
        assert client.post("/api/auth/register/professional", json=body).status_code == 422


def test_registration_cannot_choose_a_role(client):
    response = client.post("/api/auth/register", json={**NEW_USER, "role": "ADMIN"})
    assert response.status_code == 422
    with Session(get_engine()) as session:
        assert session.scalars(select(User)).all() == []


def test_duplicate_email_is_refused_whatever_its_case(client):
    client.post("/api/auth/register", json=NEW_USER)
    again = client.post("/api/auth/register", json={**NEW_USER, "email": "ASHA@TEST.EXAMPLE"})
    assert again.status_code == 409
    assert again.json()["code"] == "email_taken"


@pytest.mark.parametrize(
    "change",
    [
        {"password": "short"},
        {"password": "x" * 129},
        {"email": "not-an-email"},
        {"full_name": "   "},
        {"phone": "call me"},
    ],
)
def test_invalid_registration_never_echoes_the_password(client, change):
    body = {**NEW_USER, **change}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 422
    assert response.json()["fields"][0]["field"] == next(iter(change))
    assert body["password"] not in response.text


def test_wrong_password_and_unknown_email_look_the_same(client):
    add_user()
    wrong = client.post(
        "/api/auth/login", json={"email": "consumer@test.example", "password": "nope-nope-nope"}
    )
    unknown = client.post(
        "/api/auth/login", json={"email": "nobody@test.example", "password": "nope-nope-nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_token_lasts_sixty_minutes(client):
    add_user()
    body = client.post(
        "/api/auth/login", json={"email": "consumer@test.example", "password": PASSWORD}
    ).json()
    claims = jwt.decode(body["access_token"], options={"verify_signature": False})
    assert body["expires_in"] == 3600
    assert claims["exp"] - claims["iat"] == 3600
    assert claims["role"] == "CONSUMER"


def test_valid_token_is_accepted(client):
    add_user()
    assert _me(client, _token()).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"exp": datetime(2020, 1, 1, tzinfo=UTC)},
        {"exp": None},
        {"iss": "someone-else"},
        {"sub": "999"},
        {"sub": "not-a-number"},
        {"sub": None},
    ],
)
def test_bad_tokens_are_rejected(client, changes):
    add_user()
    response = _me(client, _token(**changes))
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_forged_tokens_are_rejected(client):
    add_user()
    claims = {"iss": "mediguard", "sub": "1", "exp": datetime.now(UTC) + timedelta(minutes=5)}
    assert (
        _me(client, jwt.encode(claims, "another-secret" * 4, algorithm="HS256")).status_code == 401
    )
    assert _me(client, jwt.encode(claims, None, algorithm="none")).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("role", [Role.CONSUMER, Role.HEALTHCARE_PROFESSIONAL])
def test_non_admins_calling_an_admin_route_are_rejected(client, role):
    response = client.get("/api/admin/users", headers=headers_for(client, role))
    assert response.status_code == 403
    assert response.json()["code"] == "role_not_allowed"


def test_admin_can_list_users_without_hashes(client):
    response = client.get("/api/admin/users", headers=headers_for(client, Role.ADMIN))
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert "hash" not in response.text


def test_admin_route_without_sign_in_is_rejected(client):
    assert client.get("/api/admin/users").status_code == 401


def test_every_admin_route_rejects_consumers(client):
    """Covers admin routes added later, without having to remember to test each one."""
    headers = headers_for(client)
    checked = 0
    for path, methods in client.app.openapi()["paths"].items():
        if not path.startswith("/api/admin"):
            continue
        for method in methods:
            url = path.replace("{", "").replace("}", "")
            assert client.request(method.upper(), url, headers=headers).status_code == 403, path
            checked += 1
    assert checked


def test_losing_the_admin_role_applies_to_tokens_already_issued(client):
    headers = headers_for(client, Role.ADMIN)
    with Session(get_engine()) as session, session.begin():
        session.scalar(select(User)).role = Role.CONSUMER
    assert client.get("/api/admin/users", headers=headers).status_code == 403


def test_a_short_jwt_secret_stops_the_app(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "too-short")
    with pytest.raises(ValidationError, match="at least 32 characters"):
        Settings(_env_file=None)
