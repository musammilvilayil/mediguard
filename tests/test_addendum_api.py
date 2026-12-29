"""Scans without an account, the preview, corrections, notes and the activity log (addendum)."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import fakes
import jwt
import pytest
import sample_images as s
from app.auth.tokens import create_check_pass
from app.config import get_settings
from app.database.connection import get_engine
from app.database.models import (
    AuditEvent,
    FlaggedReport,
    Role,
    User,
    Verification,
    VerificationFinding,
)
from app.main import create_app
from app.services import ocr, verification
from fastapi.testclient import TestClient
from helpers import PASSWORD, add_user, headers_for, sign_in
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_pipeline_api import CLEAR, _reference_data, check  # noqa: F401 (a fixture)
from test_qr import with_code

URL = "/api/verifications"


def send(client, path="", headers=None, data=CLEAR, **form):
    return client.post(
        URL + path, headers=headers or {}, files={"image": ("a.jpg", data)}, data=form
    )


def count(model) -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(model))


def events() -> list[tuple[str, int | None, dict | None]]:
    with Session(get_engine()) as session:
        rows = session.scalars(select(AuditEvent).order_by(AuditEvent.event_id))
        return [(e.event_type, e.actor_user_id, e.event_data) for e in rows]


def stored_photos() -> int:
    folder = get_settings().storage_dir
    return len(list(folder.iterdir())) if folder.exists() else 0


# --- Without an account (X0) --------------------------------------------------


def test_anybody_can_check_a_package_and_open_the_result_again(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    body = send(client).json()
    assert body["verification_status"] == "APPEARS_GENUINE"
    assert (body["actor_role"], body["is_owner"]) == ("CONSUMER", True)
    with Session(get_engine()) as session:
        assert session.scalar(select(Verification)).user_id is None

    own = {"X-Check-Pass": body["access_pass"]}
    url = f"{URL}/{body['verification_id']}"
    again = client.get(url, headers=own)
    assert again.json() == body | {"access_pass": None}
    assert client.get(f"{url}/image", headers=own).status_code == 200


def test_a_pass_opens_only_its_own_check(client):
    first, second = send(client).json(), send(client).json()
    mine = {"X-Check-Pass": first["access_pass"]}
    assert client.get(f"{URL}/{second['verification_id']}", headers=mine).status_code == 404
    # Not even a check that somebody made with an account, if the number is the same.
    number = check(client, headers_for(client))["verification_id"]
    forged = {"X-Check-Pass": create_check_pass(number)}
    assert client.get(f"{URL}/{number}", headers=forged).status_code == 404


def test_bad_passes_open_nothing(client):
    body = send(client).json()
    url = f"{URL}/{body['verification_id']}"
    claims = {"iss": "mediguard", "sub": f"check:{body['verification_id']}"}
    secret = get_settings().jwt_secret.get_secret_value()
    past, soon = datetime.now(UTC) - timedelta(1), datetime.now(UTC) + timedelta(1)
    expired = jwt.encode(claims | {"exp": past}, secret, "HS256")
    foreign = jwt.encode(claims | {"exp": soon}, "another-secret" * 4, "HS256")
    sign_in_token = headers_for(client)["Authorization"].split()[1]
    for bad in ("", "x", expired, foreign, sign_in_token):
        assert client.get(url, headers={"X-Check-Pass": bad}).status_code == 404
    # And a pass is not a way to sign in.
    bearer = {"Authorization": f"Bearer {body['access_pass']}"}
    assert client.get("/api/auth/me", headers=bearer).status_code == 401


def test_a_bad_sign_in_is_an_error_and_not_silently_anonymous(client):
    assert send(client, headers={"Authorization": "Bearer nonsense"}).status_code == 401
    assert count(Verification) == 0


def test_review_can_be_requested_without_an_account(client):
    body = send(client).json()
    own = {"X-Check-Pass": body["access_pass"]}
    request = {"verification_id": body["verification_id"], "report_reason": "Looks odd to me"}
    assert client.post("/api/reports", json=request).status_code == 404
    made = client.post("/api/reports", json=request, headers=own)
    assert (made.status_code, made.json()["review_status"]) == (201, "PENDING")
    assert client.post("/api/reports", json=request, headers=own).status_code == 409
    with Session(get_engine()) as session:
        report = session.scalar(select(FlaggedReport))
        assert (report.reported_by, report.reporter_role) == (None, Role.CONSUMER)

    admin = headers_for(client, Role.ADMIN)
    (listed,) = client.get("/api/admin/reports", headers=admin).json()["items"]
    assert (listed["reporter_name"], listed["reporter_role"]) == (None, "CONSUMER")
    answer = {"review_status": "RESOLVED", "admin_remarks": "Thank you"}
    client.patch(f"/api/admin/reports/{listed['report_id']}", json=answer, headers=admin)
    seen = client.get(f"{URL}/{body['verification_id']}", headers=own).json()
    assert seen["reports"][0]["admin_remarks"] == "Thank you"


@pytest.fixture
def strict_client(monkeypatch):
    monkeypatch.setenv("MAX_ANONYMOUS_CHECKS_PER_10_MINUTES", "2")
    monkeypatch.setenv("MAX_ANONYMOUS_REPORTS_PER_HOUR", "1")
    monkeypatch.setenv("BEHIND_PROXY", "true")
    get_settings.cache_clear()
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        yield client


def test_anonymous_checks_are_limited_by_address(strict_client):
    here, there = {"X-Real-IP": "203.0.113.1"}, {"X-Real-IP": "203.0.113.2"}
    codes = [send(strict_client, headers=here).status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    assert send(strict_client, headers=there).status_code == 201
    # Previews are counted apart, and people with an account are not affected.
    codes = [send(strict_client, "/preview", here).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert send(strict_client, headers=headers_for(strict_client) | here).status_code == 201


def test_anonymous_review_requests_are_limited_by_address(strict_client):
    codes = []
    for _ in range(2):
        body = send(strict_client).json()
        request = {"verification_id": body["verification_id"], "report_reason": "Looks odd"}
        own = {"X-Check-Pass": body["access_pass"]}
        codes.append(strict_client.post("/api/reports", json=request, headers=own).status_code)
    assert codes == [201, 429]


# --- The preview (X7) ---------------------------------------------------------


def test_the_preview_reads_and_saves_nothing(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE, "Mfg by SAMPLE Northfield Labs")
    body = send(client, "/preview").json()
    values = {name: field["value"] if field else None for name, field in body["fields"].items()}
    assert values == {
        "medicine_name": "Samplomol 500",
        "composition": None,
        "batch_number": "SMP2401A",
        "manufacturer": "SAMPLE Northfield Labs",
        "manufacturing_date": "03/2025",
        "expiry_date": "02/2028",
    }
    assert (body["text_lines"], body["quality"]["score"]) == (4, 100)
    for field in filter(None, body["fields"].values()):
        assert len(field["area"]) == 4
        assert all(0 <= share <= 1 for corner in field["area"] for share in corner)
    assert body["explanation"] is None
    assert count(Verification) == stored_photos() == 0


def test_the_check_after_a_preview_does_not_read_again(client, monkeypatch):
    looks = [fakes.lines(*fakes.GENUINE)]
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", lambda _pixels: looks.pop(0))
    read = send(client, "/preview").json()["fields"]
    # The page sends an empty field for what was not read. That is not a change either.
    form = {name: field["value"] if field else "" for name, field in read.items()}
    assert "" in form.values()
    body = send(client, **form).json()
    assert looks == []
    assert body["verification_status"] == "APPEARS_GENUINE"
    assert body["fields_edited_by_user"] == {}


def test_photos_that_were_read_before_are_opened_one_at_a_time(client, monkeypatch):
    """Each large photo needs over 100 MB, and nothing else limits how many arrive at once."""
    assert send(client, "/preview").status_code == 200
    opened, most, real = [], [], verification.prepare_upload

    def slow(data, settings):
        opened.append(1)
        most.append(len(opened))
        time.sleep(0.05)
        opened.pop()
        return real(data, settings)

    monkeypatch.setattr(verification, "prepare_upload", slow)
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: send(client, "/preview").status_code, range(4)))
    assert answers == [200] * 4
    assert most == [1] * 4


def test_a_preview_of_an_unusable_photo_explains_why(client):
    body = send(client, "/preview", data=s.to_bytes(s.darkened(s.package_photo(0), 0.1))).json()
    assert body["quality"]["usable"] is False
    assert "too dark" in body["explanation"]
    assert set(body["fields"].values()) == {None}


def test_changed_details_are_marked_and_the_original_is_kept(client, monkeypatch):
    fakes.package_says(monkeypatch, "Samplomol 500", "BATCH SMP24O1A", "MFG 03/2025")
    body = send(
        client, batch_number="SMP2401A", expiry_date="02/2028", medicine_name="Samplomol 500"
    )
    assert body.status_code == 201, body.text
    body = body.json()
    assert body["fields_edited_by_user"] == {"batch_number": "SMP24O1A", "expiry_date": None}
    assert body["ocr_batch_number"] == "SMP2401A"
    assert body["verification_status"] == "APPEARS_GENUINE"
    sources = {field["field"]: field["source"] for field in body["fields"]}
    assert (sources["batch_number"], sources["medicine_name"]) == ("typed", "photo")
    with Session(get_engine()) as session:
        saved = session.scalar(select(Verification)).details
        assert saved.fields_edited_by_user == {"batch_number": "SMP24O1A", "expiry_date": None}


def test_a_date_that_is_none_is_refused_before_anything_is_read(client, monkeypatch):
    fakes.text_reader_breaks(monkeypatch)
    response = send(client, expiry_date="next year")
    assert (response.status_code, response.json()["code"]) == (422, "invalid_date")
    assert "expiry date" in response.json()["detail"]


# --- What a result holds (X8) -------------------------------------------------


def test_a_complete_result(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.WRONG_DATE, "Mfg by SAMPLE Northfield Labs")
    body = send(client).json()
    assert body["verification_status"] == "SUSPICIOUS"
    assert "Do not use it based on this check alone" in body["recommendation"]
    assert 80 < body["confidence"] <= 100
    assert "not the chance" in body["confidence_meaning"]
    assert any("02/2030" in text and "29 Feb 2028" in text for text in body["issues"])
    assert any("SMP2401A" in text for text in body["evidence"])
    assert body["record"]["manufacturer"] == "SAMPLE Northfield Labs"
    assert body["record"]["expiry_date"] == "2028-02-29"
    assert [f["status"] for f in body["other_fields"]] == ["unavailable", "exact"]
    assert set(body["models"]) == {
        "Package detection", "Text reading", "Visual model", "Gemini", "Rules",
    }  # fmt: skip
    assert "laboratory" in body["disclaimer"]
    assert count(VerificationFinding) == len(body["issues"]) + len(body["evidence"])


def test_a_detail_that_was_emptied_in_the_form_is_not_taken_from_the_photo(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    assert send(client, batch_number="").json()["ocr_batch_number"] is None
    body = send(client, batch_number=" ", manufacturer="").json()
    assert body["fields_edited_by_user"] == {"batch_number": "SMP2401A"}
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert body["finding"] == "No batch number was found on this side"


def test_a_qr_code_is_shown_and_compared(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    body = send(client, data=s.to_bytes(with_code("batch=ZZZ999"))).json()
    assert body["qr"] == {"found": True, "payload": "batch=ZZZ999", "batch": "ZZZ999"}
    assert body["verification_status"] == "SUSPICIOUS"
    assert body["finding"] == "The QR code and the print name different batches"
    assert any("QR code names batch" in text for text in body["issues"])


# --- Staff (X8) ---------------------------------------------------------------


@pytest.fixture
def suspicious(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.WRONG_DATE)
    consumer = headers_for(client)
    return check(client, consumer)["verification_id"], consumer


def test_admins_can_write_notes_that_others_do_not_see(client, suspicious):
    number, consumer = suspicious
    staff = headers_for(client, Role.ADMIN)
    url = f"{URL}/{number}/notes"
    body = client.patch(url, json={"professional_notes": "Asked the maker."}, headers=staff).json()
    assert (body["professional_notes"], body["notes_by"]) == ("Asked the maker.", "Test User")
    assert body["notes_at"]
    own = client.get(f"{URL}/{number}", headers=consumer).json()
    assert own["professional_notes"] is own["notes_by"] is None
    assert client.patch(url, json={"professional_notes": "x"}, headers=consumer).status_code == 403
    listed = client.get(f"{URL}/history", params={"scope": "suspicious"}, headers=staff).json()
    assert listed["items"][0]["has_notes"] is True
    for wanted, total in ((True, 1), (False, 0)):
        params = {"scope": "suspicious", "has_notes": wanted}
        found = client.get(f"{URL}/history", params=params, headers=staff).json()
        assert found["total"] == total
    # Consumers do not learn from the filter that there are notes.
    for wanted in (True, False):
        found = client.get(f"{URL}/history", params={"has_notes": wanted}, headers=consumer)
        assert found.json()["total"] == 1
    emptied = client.patch(url, json={"professional_notes": None}, headers=staff).json()
    assert emptied["professional_notes"] is None


def test_only_admins_write_notes(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    number = check(client, headers_for(client))["verification_id"]
    url = f"{URL}/{number}/notes"
    staff = headers_for(client, Role.HEALTHCARE_PROFESSIONAL)
    assert client.patch(url, json={"professional_notes": "x"}, headers=staff).status_code == 403


def test_staff_totals_include_their_own_work(client, suspicious):
    staff = headers_for(client, Role.ADMIN)
    check(client, staff)
    send(client)
    body = client.get("/api/stats", headers=staff).json()
    assert body["total"] == 3
    assert body["by_role"] == {
        "CONSUMER": 2, "HEALTHCARE_PROFESSIONAL": 0, "ADMIN": 1,
    }  # fmt: skip
    assert body["mine"]["SUSPICIOUS"] == 1
    assert body["waiting"] == {
        "unassigned_reviews": 0, "open_reports": 0, "code_reviews": 0, "new_professionals": 0,
    }  # fmt: skip


def test_people_can_change_their_name_but_not_their_role(client):
    headers = headers_for(client)
    body = client.patch("/api/auth/me", json={"full_name": " New Name "}, headers=headers).json()
    assert body["full_name"] == "New Name"
    for bad in (
        {"full_name": ""},
        {"full_name": "x", "role": "ADMIN"},
        {"full_name": "x", "email": "a@b.co"},
    ):
        assert client.patch("/api/auth/me", json=bad, headers=headers).status_code == 422


def test_changing_the_password_needs_the_current_one(client):
    headers = headers_for(client)
    new = "another-long-password"
    body = {"current_password": "wrong-password", "new_password": new}
    assert client.post("/api/auth/password", json=body, headers=headers).status_code == 403
    body["current_password"] = PASSWORD
    assert client.post("/api/auth/password", json=body, headers=headers).status_code == 204
    assert sign_in(client, "consumer@test.example", new)


# --- Admin (X8) ---------------------------------------------------------------


def test_admins_add_staff_and_switch_accounts_off_and_on(client):
    admin = headers_for(client, Role.ADMIN)
    person = {
        "full_name": "Pat Example", "email": "pat@test.example",
        "password": PASSWORD, "role": "HEALTHCARE_PROFESSIONAL",
    }  # fmt: skip
    made = client.post("/api/admin/users", json=person, headers=admin)
    assert (made.status_code, made.json()["role"]) == (201, "HEALTHCARE_PROFESSIONAL")
    assert client.post("/api/admin/users", json=person, headers=admin).status_code == 409
    for bad in ({"role": "CONSUMER"}, {"password": "short"}):
        new = person | {"email": "other@test.example"} | bad
        assert client.post("/api/admin/users", json=new, headers=admin).status_code == 422

    theirs = sign_in(client, "pat@test.example")
    url = f"/api/admin/users/{made.json()['user_id']}"
    assert client.patch(url, json={"is_active": False}, headers=admin).json()["is_active"] is False
    assert client.get("/api/auth/me", headers=theirs).json()["code"] == "account_disabled"
    login = {"email": "pat@test.example", "password": PASSWORD}
    assert client.post("/api/auth/login", json=login).json()["code"] == "account_disabled"
    wrong = client.post("/api/auth/login", json=login | {"password": "wrong-password"})
    assert wrong.json()["code"] == "wrong_credentials"  # tells nothing about the account
    assert client.patch(url, json={"is_active": True}, headers=admin).json()["is_active"] is True
    assert client.get("/api/auth/me", headers=theirs).status_code == 200


def test_admins_cannot_switch_themselves_off(client):
    admin = headers_for(client, Role.ADMIN)
    number = client.get("/api/auth/me", headers=admin).json()["user_id"]
    url = f"/api/admin/users/{number}"
    assert client.patch(url, json={"is_active": False}, headers=admin).status_code == 409
    assert client.patch(url, json={}, headers=admin).status_code == 422


def test_manufacturers_can_be_managed(client):
    admin = headers_for(client, Role.ADMIN)
    url = "/api/admin/manufacturers"
    made = client.post(url, json={"name": "Quince Labs", "country": "India"}, headers=admin)
    assert (made.status_code, made.json()["medicine_count"]) == (201, 0)
    number = made.json()["manufacturer_id"]
    assert client.post(url, json={"name": "quince labs"}, headers=admin).status_code == 409
    assert client.get(url, params={"q": "quince"}, headers=admin).json()["total"] == 1

    medicine = {"medicine_name": "Quincol", "manufacturer": "QUINCE LABS"}
    added = client.post("/api/admin/medicines", json=medicine, headers=admin).json()
    assert (added["manufacturer_id"], added["manufacturer"]) == (number, "Quince Labs")
    client.patch(f"{url}/{number}", json={"name": "Quince Pharma"}, headers=admin)
    found = client.get("/api/admin/medicines", params={"q": "quince pharma"}, headers=admin).json()
    assert found["items"][0]["medicine_name"] == "Quincol"
    assert client.delete(f"{url}/{number}", headers=admin).json()["code"] == "has_medicines"
    client.delete(f"/api/admin/medicines/{added['medicine_id']}", headers=admin)
    assert client.delete(f"{url}/{number}", headers=admin).status_code == 204
    assert client.get(url, headers=headers_for(client)).status_code == 403


def test_a_new_manufacturer_name_on_a_medicine_is_added(client):
    admin = headers_for(client, Role.ADMIN)
    before = client.get("/api/admin/manufacturers", headers=admin).json()["total"]
    medicine = {"medicine_name": "Quincol", "manufacturer": "Brand New Labs"}
    client.post("/api/admin/medicines", json=medicine, headers=admin)
    assert client.get("/api/admin/manufacturers", headers=admin).json()["total"] == before + 1


# --- The activity log (X1) ----------------------------------------------------


def test_admin_actions_are_logged(client, suspicious):
    number, consumer = suspicious
    report = client.post(
        "/api/reports",
        json={"verification_id": number, "report_reason": "Looks odd"},
        headers=consumer,
    ).json()["report_id"]
    admin = headers_for(client, Role.ADMIN)
    me = client.get("/api/auth/me", headers=admin).json()["user_id"]
    before = len(events())

    def call(method, path, **body):
        response = client.request(method, f"/api{path}", json=body or None, headers=admin)
        assert response.status_code < 300, response.text
        return response.json() if response.content else None

    user = call(
        "POST",
        "/admin/users",
        full_name="P",
        email="p@test.example",
        password=PASSWORD,
        role="HEALTHCARE_PROFESSIONAL",
    )["user_id"]
    call("PATCH", f"/admin/users/{user}", role="ADMIN")
    call("PATCH", f"/admin/users/{user}", role="ADMIN")  # no change, so no event
    call("PATCH", f"/admin/users/{user}", is_active=False)
    call("PATCH", f"/admin/users/{user}", is_active=True)
    maker = call("POST", "/admin/manufacturers", name="Quince")["manufacturer_id"]
    call("PATCH", f"/admin/manufacturers/{maker}", name="Quince Labs")
    medicine = call("POST", "/admin/medicines", medicine_name="Q", manufacturer="Quince Labs")[
        "medicine_id"
    ]
    call("PATCH", f"/admin/medicines/{medicine}", medicine_name="Q2", manufacturer="Quince Labs")
    batch = call("POST", f"/admin/medicines/{medicine}/batches", batch_number="Q1")["batch_id"]
    call("PATCH", f"/admin/batches/{batch}", batch_number="Q2")
    call("DELETE", f"/admin/batches/{batch}")
    call("DELETE", f"/admin/medicines/{medicine}")
    call("DELETE", f"/admin/manufacturers/{maker}")
    call("PATCH", f"/admin/reports/{report}", review_status="RESOLVED")
    call("PATCH", f"/verifications/{number}/notes", professional_notes="Secret remark")
    client.get(f"{URL}/export", params={"scope": "all", "q": "samplomol"}, headers=admin)

    made = events()[before:]
    assert [name for name, *_ in made] == [
        "user_created", "user_role_changed", "user_disabled", "user_enabled",
        "manufacturer_added", "manufacturer_changed", "medicine_added", "medicine_changed",
        "batch_added", "batch_changed", "batch_deleted", "medicine_deleted",
        "manufacturer_deleted", "report_reviewed", "notes_changed", "history_exported",
    ]  # fmt: skip
    assert {actor for _, actor, _ in made} == {me}
    assert made[1][2] == {"user_id": user, "before": "HEALTHCARE_PROFESSIONAL", "after": "ADMIN"}
    for private in ("Secret remark", PASSWORD, "p@test.example", "samplomol"):
        assert private not in str(made)


def test_sign_ins_are_logged_without_the_email(client):
    number = add_user()
    for email, password in (("consumer@test.example", "wrong"), ("nobody@test.example", "wrong")):
        client.post("/api/auth/login", json={"email": email, "password": password})
    sign_in(client, "consumer@test.example")
    assert events() == [
        ("sign_in_failed", None, {"user_id": number}),
        ("sign_in_failed", None, {"user_id": None}),
        ("signed_in", number, None),
    ]


def test_a_refused_change_is_not_logged(client):
    admin = headers_for(client, Role.ADMIN)
    before = events()
    body = {"name": "SAMPLE Northfield Labs"}
    assert client.post("/api/admin/manufacturers", json=body, headers=admin).status_code == 409
    assert events() == before


def test_the_activity_page_is_for_admins_and_can_be_filtered(client):
    url = "/api/activity"
    assert client.get(url).status_code == 401
    for role in (Role.CONSUMER, Role.HEALTHCARE_PROFESSIONAL):
        assert client.get(url, headers=headers_for(client, role)).status_code == 403
    admin = headers_for(client, Role.ADMIN)
    client.post("/api/admin/manufacturers", json={"name": "Quince"}, headers=admin)

    def found(**params):
        return client.get(url, params=params, headers=admin).json()

    everything = found()
    assert everything["total"] == 4
    assert everything["items"][0]["event_type"] == "manufacturer_added"
    assert everything["items"][0]["actor_name"] == "Test User"
    assert found(event_type="signed_in")["total"] == 3
    assert found(actor="admin@test")["total"] == 2
    assert found(date_to="2020-01-01")["total"] == 0
    assert found(limit=1, offset=1)["items"][0]["event_type"] == "signed_in"
    assert client.get(url, params={"event_type": "x"}, headers=admin).status_code == 422


# --- What the website asks first ----------------------------------------------


def test_demo_accounts_are_offered_but_never_in_production(client, monkeypatch):
    offered = client.get("/api/features").json()["demo_accounts"]
    assert {account["role"] for account in offered} == set(Role)
    for name, value in (("APP_ENV", "production"), ("SEED_DEMO_DATA", "false")):
        with monkeypatch.context() as changed:
            changed.setenv(name, value)
            get_settings.cache_clear()
            assert client.get("/api/features").json()["demo_accounts"] == []
        get_settings.cache_clear()


def test_a_failed_save_leaves_no_photo_behind(client, monkeypatch):
    def fail(*_args, **_options):
        raise RuntimeError("made up")

    monkeypatch.setattr("app.services.verification.new_verification", fail)
    assert send(client).status_code == 500
    assert stored_photos() == count(Verification) == 0


def test_registration_still_gives_a_consumer_with_history(client):
    person = {"full_name": "A", "email": "a@test.example", "password": PASSWORD}
    assert client.post("/api/auth/register", json=person).json()["user"]["role"] == "CONSUMER"
    headers = sign_in(client, "a@test.example")
    check(client, headers)
    assert client.get(f"{URL}/history", headers=headers).json()["total"] == 1
    assert count(User) == 1
