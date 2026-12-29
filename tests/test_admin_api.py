"""Users, medicines, batches, statistics and exports."""

from datetime import UTC, datetime, timedelta

import fakes
import pytest
import sample_images as s
from app.database.connection import get_engine
from app.database.models import Role, User, Verification
from app.database.seed import seed_reference_data
from helpers import add_user, headers_for, sign_in
from sqlalchemy import select, update
from sqlalchemy.orm import Session

CLEAR = s.to_bytes(s.package_photo(0, 1000, 750))
TABLET = {"medicine_name": "Testamol 500", "manufacturer": "Sample Pharma"}


@pytest.fixture(autouse=True)
def _reference_data():
    with Session(get_engine()) as session, session.begin():
        seed_reference_data(session)


@pytest.fixture
def admin(client):
    return headers_for(client, Role.ADMIN)


def check(client, headers, monkeypatch, text) -> dict:
    fakes.package_says(monkeypatch, *text)
    files = {"image": ("a.jpg", CLEAR)}
    return client.post("/api/verifications", headers=headers, files=files).json()


# --- Users ------------------------------------------------------------------------


def test_users_can_be_searched_and_never_show_a_password_hash(client, admin):
    add_user(email="asha@shop.example")
    body = client.get("/api/admin/users?q=ASHA", headers=admin).json()
    assert (body["total"], body["items"][0]["email"]) == (1, "asha@shop.example")
    assert "password" not in str(body)
    assert client.get("/api/admin/users?role=ADMIN", headers=admin).json()["total"] == 1
    assert client.get("/api/admin/users?q=%25", headers=admin).json()["total"] == 0


def test_a_new_role_works_at_once(client, admin):
    number = add_user(email="asha@shop.example")
    theirs = sign_in(client, "asha@shop.example")
    assert client.get("/api/expert-reviews/assigned", headers=theirs).status_code == 403
    response = client.patch(
        f"/api/admin/users/{number}", headers=admin, json={"role": "HEALTHCARE_PROFESSIONAL"}
    )
    assert response.json()["role"] == "HEALTHCARE_PROFESSIONAL"
    assert client.get("/api/expert-reviews/assigned", headers=theirs).status_code == 200


def test_admins_cannot_change_their_own_role(client, admin):
    with Session(get_engine()) as session:
        me = session.scalar(select(User.user_id))
    response = client.patch(f"/api/admin/users/{me}", headers=admin, json={"role": "CONSUMER"})
    assert (response.status_code, response.json()["code"]) == (409, "own_role")


def test_bad_role_changes_are_refused(client, admin):
    number = add_user()
    url = f"/api/admin/users/{number}"
    assert client.patch(url, headers=admin, json={"role": "ROOT"}).status_code == 422
    extra = {"role": "ADMIN", "email": "x@y.example"}
    assert client.patch(url, headers=admin, json=extra).status_code == 422
    missing = client.patch("/api/admin/users/999", headers=admin, json={"role": "ADMIN"})
    assert missing.status_code == 404


# --- Medicines and batches ----------------------------------------------------------


def test_medicine_and_batch_from_start_to_finish(client, admin, monkeypatch):
    medicine = client.post("/api/admin/medicines", headers=admin, json=TABLET)
    assert medicine.status_code == 201
    number = medicine.json()["medicine_id"]
    batches = f"/api/admin/medicines/{number}/batches"
    dates = {"manufacturing_date": "2026-01-01", "expiry_date": "2028-12-31"}
    batch = client.post(batches, headers=admin, json={"batch_number": "TST-001", **dates})
    assert batch.status_code == 201

    # The new record is used by the next check.
    text = ("Testamol 500", "BATCH TST001", "MFG 01/2026 EXP 12/2028")
    assert check(client, admin, monkeypatch, text)["verification_status"] == "APPEARS_GENUINE"

    url = f"/api/admin/batches/{batch.json()['batch_id']}"
    in_use = client.delete(url, headers=admin)
    assert (in_use.status_code, in_use.json()["code"]) == (409, "batch_in_use")
    body = {"batch_number": "TST-001", **dates, "expiry_date": "2029-12-31"}
    assert client.patch(url, headers=admin, json=body).json()["expiry_date"] == "2029-12-31"
    assert check(client, admin, monkeypatch, text)["verification_status"] == "SUSPICIOUS"

    renamed = {**TABLET, "medicine_name": "Testamol Forte 500", "strength": "500 mg"}
    changed = client.patch(f"/api/admin/medicines/{number}", headers=admin, json=renamed).json()
    assert (changed["medicine_name"], changed["batch_count"]) == ("Testamol Forte 500", 1)
    blocked = client.delete(f"/api/admin/medicines/{number}", headers=admin)
    assert (blocked.status_code, blocked.json()["code"]) == (409, "has_batches")


def test_unused_records_can_be_deleted(client, admin):
    number = client.post("/api/admin/medicines", headers=admin, json=TABLET).json()["medicine_id"]
    batches = f"/api/admin/medicines/{number}/batches"
    batch = client.post(batches, headers=admin, json={"batch_number": "T1"}).json()["batch_id"]
    assert client.delete(f"/api/admin/batches/{batch}", headers=admin).status_code == 204
    assert client.get(batches, headers=admin).json() == []
    assert client.delete(f"/api/admin/medicines/{number}", headers=admin).status_code == 204
    assert client.get(batches, headers=admin).status_code == 404


def test_the_same_batch_cannot_be_added_twice(client, admin):
    url = _batches_url(client, admin, "Samplomol 500")
    for number in ("SMP2401A", "smp-2401a", "SMP 2401 A"):
        response = client.post(url, headers=admin, json={"batch_number": number})
        assert (response.status_code, response.json()["code"]) == (409, "duplicate_batch")
    # Another medicine may use the same number.
    other = _batches_url(client, admin, "Mockazole 20")
    body = {"batch_number": "SMP2401A"}
    assert client.post(other, headers=admin, json=body).status_code == 201


@pytest.mark.parametrize(
    "batch",
    [
        {"batch_number": ""},
        {"batch_number": "---"},
        {"batch_number": "A1", "manufacturing_date": "2026-02-01", "expiry_date": "2026-01-01"},
        {"batch_number": "A1", "expiry_date": "soon"},
        {"batch_number": "A1", "medicine_id": 2},
    ],
)
def test_bad_batches_are_refused(client, admin, batch):
    url = _batches_url(client, admin, "Samplomol 500")
    assert client.post(url, headers=admin, json=batch).status_code == 422


def test_medicines_can_be_found_by_name_maker_or_batch(client, admin):
    for query in ("samplomol", "SMP2401A"):
        names = [
            item["medicine_name"]
            for item in client.get(
                "/api/admin/medicines", headers=admin, params={"q": query}
            ).json()["items"]
        ]
        assert "Samplomol 500" in names
        assert "Mockazole 20" not in names


def _batches_url(client, admin, name: str) -> str:
    found = client.get("/api/admin/medicines", headers=admin, params={"q": name}).json()["items"]
    number = next(item["medicine_id"] for item in found if item["medicine_name"] == name)
    return f"/api/admin/medicines/{number}/batches"


# --- Statistics ----------------------------------------------------------------------


@pytest.fixture
def three_checks(client, monkeypatch):
    consumer = headers_for(client)
    for text in (fakes.GENUINE, fakes.WRONG_DATE, fakes.WRONG_DATE):
        check(client, consumer, monkeypatch, text)
    return consumer


def test_statistics_add_up(client, three_checks):
    with Session(get_engine()) as session, session.begin():
        yesterday = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=1)
        long_ago = yesterday - timedelta(days=60)
        for number, when in ((2, yesterday), (3, long_ago)):
            session.execute(
                update(Verification)
                .where(Verification.verification_id == number)
                .values(verification_date=when)
            )
    staff = headers_for(client, Role.ADMIN)
    body = client.get("/api/stats?days=7", headers=staff).json()
    assert body["total"] == 2
    assert body["by_status"] == {"APPEARS_GENUINE": 1, "SUSPICIOUS": 1, "UNABLE_TO_VERIFY": 0}
    assert len(body["daily"]) == 7
    assert body["daily"][-1]["APPEARS_GENUINE"] == 1
    assert body["daily"][-2]["SUSPICIOUS"] == 1
    assert body["top_suspicious"] == [{"medicine_name": "Samplomol 500", "count": 1}]
    nothing = {"medicine_name": 0, "batch_number": 0, "manufacturing_date": 0}
    assert body["conflicts"] == {**nothing, "expiry_date": 1}
    assert client.get("/api/stats?days=90", headers=staff).json()["total"] == 3


def test_admin_statistics(client, admin, three_checks):
    flag = {"verification_id": 2, "report_reason": "Looks wrong"}
    client.post("/api/reports", headers=three_checks, json=flag)
    body = client.get("/api/admin/stats", headers=admin).json()
    assert body["verifications"]["total"] == 3
    assert body["users_by_role"] == {
        "CONSUMER": 1,
        "HEALTHCARE_PROFESSIONAL": 0,
        "ADMIN": 1,
    }
    assert body["reports_by_status"]["PENDING"] == 1
    assert (body["medicines"], body["batches"]) == (16, 42)
    assert {event["kind"] for event in body["activity"]} == {"check", "report", "registration"}


def test_lists_say_which_details_differ(client, three_checks):
    items = client.get("/api/verifications/history", headers=three_checks).json()["items"]
    differs = {item["verification_status"]: item["conflicts"] for item in items}
    assert differs == {"APPEARS_GENUINE": [], "SUSPICIOUS": ["expiry_date"]}


def test_statistics_are_for_staff(client):
    assert client.get("/api/stats", headers=headers_for(client)).status_code == 403
    assert client.get("/api/stats").status_code == 401


# --- Export ----------------------------------------------------------------------------


def test_csv_has_the_same_checks_as_the_history_page(client, three_checks):
    response = client.get("/api/verifications/export?status=SUSPICIOUS", headers=three_checks)
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    rows = response.content.decode("utf-8-sig").splitlines()
    assert rows[0].startswith("Check,Date (UTC),Result")
    assert len([row for row in rows if ",Suspicious," in row]) == 2
    assert "Appears genuine" not in response.text
    assert "not laboratory confirmation" in response.text


def test_text_from_a_photo_cannot_become_a_spreadsheet_formula(client, monkeypatch):
    headers = headers_for(client)
    check(client, headers, monkeypatch, ("=HYPERLINK Samplomol", "BATCH ZZ123", "EXP 01/2030"))
    text = client.get("/api/verifications/export", headers=headers).content.decode("utf-8-sig")
    assert "HYPERLINK" in text
    assert ",=HYPERLINK" not in text


def test_pdf_export_survives_letters_its_fonts_do_not_have(client, monkeypatch):
    headers = headers_for(client)
    check(client, headers, monkeypatch, ("Дротаверин forte", "BATCH ZZ123", "EXP 01/2030"))
    response = client.get("/api/verifications/export?format=pdf", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")


def test_exports_follow_the_same_access_rules(client, three_checks):
    url = "/api/verifications/export"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=three_checks, params={"scope": "all"}).status_code == 403
    other = headers_for(client, Role.HEALTHCARE_PROFESSIONAL)
    assert client.get(url, headers=other, params={"scope": "suspicious"}).status_code == 403
    staff = headers_for(client, Role.ADMIN)
    text = client.get(url, headers=staff, params={"scope": "suspicious"}).text
    assert text.count(",Suspicious,") == 2
    assert client.get(url, headers=staff, params={"format": "xlsx"}).status_code == 422
