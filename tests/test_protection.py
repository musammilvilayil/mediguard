"""Rate limits, cross-origin rules, and logs without private data."""

import logging

import pytest
from app.config import get_settings
from app.main import create_app
from app.services.limits import Limits, RateLimit
from fastapi.testclient import TestClient
from helpers import PASSWORD, add_user, headers_for, sign_in

WEBSITE = "http://localhost:5173"


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def strict_client(monkeypatch):
    monkeypatch.setenv("MAX_WRONG_PASSWORDS", "3")
    monkeypatch.setenv("MAX_NEW_ACCOUNTS_PER_HOUR", "2")
    monkeypatch.setenv("MAX_CHECKS_PER_10_MINUTES", "2")
    get_settings.cache_clear()
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        yield client


def _try(client, password=f"not-{PASSWORD}", email="consumer@test.example"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


# --- Limits ---


def test_a_limit_opens_again_when_the_oldest_use_has_passed():
    clock = Clock()
    limit = RateLimit(2, 60, clock)
    assert limit.use("a") == 0
    clock.now = 20
    assert limit.use("a") == 0
    assert limit.use("a") == 40
    assert limit.use("b") == 0
    clock.now = 60
    assert limit.use("a") == 0
    assert limit.use("a") == 20


def test_refused_uses_do_not_extend_the_wait():
    clock = Clock()
    limit = RateLimit(1, 60, clock)
    limit.use("a")
    for clock.now in range(1, 60):
        assert limit.use("a") > 0
    clock.now = 60
    assert limit.use("a") == 0


def test_old_addresses_do_not_fill_the_memory(monkeypatch):
    monkeypatch.setattr("app.services.limits._MANY_KEYS", 100)
    clock = Clock()
    limit = RateLimit(5, 60, clock)
    for number in range(100):
        limit.use(number)
    clock.now = 61
    limit.use("new")
    assert len(limit._uses) == 1


def test_signing_in_pauses_after_too_many_wrong_passwords(strict_client):
    add_user()
    assert [_try(strict_client).status_code for _ in range(3)] == [401] * 3
    refused = _try(strict_client, PASSWORD)  # even the right one now has to wait
    assert refused.status_code == 429
    assert refused.json()["code"] == "too_many_attempts"
    assert refused.json()["retryable"] is True
    assert 0 < int(refused.headers["Retry-After"]) <= 15 * 60
    # Someone else at the same address is not locked out.
    add_user(email="other@test.example")
    assert _try(strict_client, PASSWORD, "other@test.example").status_code == 200


def test_the_right_password_clears_earlier_mistakes(strict_client):
    add_user()
    for _ in range(4):
        assert [_try(strict_client).status_code for _ in range(2)] == [401] * 2
        assert _try(strict_client, PASSWORD).status_code == 200


def test_an_unknown_email_is_limited_in_the_same_way(strict_client):
    codes = [_try(strict_client, email="nobody@test.example").status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]


def test_one_address_cannot_go_through_many_accounts(strict_client):
    codes = [_try(strict_client, email=f"n{i}@test.example").status_code for i in range(31)]
    assert codes == [401] * 30 + [429]


def test_new_accounts_are_limited(strict_client):
    def register(number):
        body = {"full_name": "New", "email": f"new{number}@test.example", "password": PASSWORD}
        return strict_client.post("/api/auth/register", json=body).status_code

    assert [register(n) for n in range(3)] == [201, 201, 429]


def test_checks_are_limited_per_account(strict_client):
    mine = headers_for(strict_client)
    add_user(email="other@test.example")
    other = sign_in(strict_client, "other@test.example")

    def upload(headers):
        files = {"image": ("photo.jpg", b"not a photo", "image/jpeg")}
        return strict_client.post("/api/verifications", files=files, headers=headers).status_code

    assert [upload(mine) for _ in range(3)] == [415, 415, 429]
    assert upload(other) == 415


@pytest.mark.parametrize(
    ("behind_proxy", "expected"), [(True, "203.0.113.9"), (False, "testclient")]
)
def test_a_stated_address_counts_only_behind_the_proxy(behind_proxy, expected):
    from starlette.requests import Request

    settings = get_settings().model_copy(update={"behind_proxy": behind_proxy})
    headers = [(b"x-real-ip", b"203.0.113.9")]
    request = Request({"type": "http", "headers": headers, "client": ("testclient", 1)})
    assert Limits(settings).address(request) == expected


# --- Other websites ---


@pytest.mark.parametrize(("origin", "allowed"), [(WEBSITE, True), ("https://evil.example", False)])
def test_only_the_website_may_call_from_a_browser(client, origin, allowed):
    ask = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,x-check-key",
    }
    answer = client.options("/api/verifications", headers=ask)
    assert (answer.status_code == 200) is allowed
    assert (answer.headers.get("access-control-allow-origin") == origin) is allowed
    plain = client.get("/api/health", headers={"Origin": origin})
    assert (plain.headers.get("access-control-allow-origin") == origin) is allowed
    assert "access-control-allow-credentials" not in plain.headers


# --- Logs ---


@pytest.fixture
def log(caplog):
    caplog.set_level(logging.DEBUG)
    return caplog


def test_the_log_names_the_route_but_not_the_person_or_the_search(client, log):
    headers = headers_for(client)
    log.clear()
    client.get("/api/verifications/history?q=Secretol", headers=headers)
    client.get("/api/verifications/4711", headers=headers)
    client.get("/api/4711/nothing-here")
    ours = [r.getMessage() for r in log.records if r.name == "mediguard"]
    assert ours[0].startswith("GET /api/verifications/history 200 ")
    assert ours[1].startswith("GET /api/verifications/{verification_id} 404 ")
    assert ours[2].startswith("GET (no such address) 404 ")
    for private in ("Secretol", "4711", "consumer@test.example", "testclient"):
        assert private not in "\n".join(ours)


def test_healthy_health_checks_are_not_logged(client, log):
    client.get("/api/health")
    assert not [r for r in log.records if r.name == "mediguard"]


def test_an_unexpected_error_is_answered_and_logged_without_its_text(client, log, monkeypatch):
    def broken(*_args):
        raise RuntimeError("could not handle secret@person.example")

    monkeypatch.setattr("app.routes.auth.verify_password", broken)
    # An error that reaches the server would be logged there in full. None may.
    strict = TestClient(client.app, raise_server_exceptions=True)
    answer = _try(strict)
    assert answer.status_code == 500
    assert answer.json()["code"] == "internal_error"
    assert answer.json()["retryable"] is True
    written = "\n".join(r.getMessage() + (r.exc_text or "") for r in log.records)
    assert "RuntimeError at test_protection.py" in written
    assert "secret@person.example" not in written
