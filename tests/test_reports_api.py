"""Flagging a check and the admin's review."""

import fakes
import pytest
import sample_images as s
from app.database.connection import get_engine
from app.database.models import FlaggedReport, Role, Verification
from app.database.seed import seed_reference_data
from helpers import add_user, headers_for, sign_in
from sqlalchemy import select
from sqlalchemy.orm import Session

CLEAR = s.to_bytes(s.package_photo(0, 1000, 750))
REASON = "The box looks different from my last one."


@pytest.fixture(autouse=True)
def _reference_data():
    with Session(get_engine()) as session, session.begin():
        seed_reference_data(session)


def check(client, headers, monkeypatch, text=fakes.WRONG_DATE) -> int:
    fakes.package_says(monkeypatch, *text)
    response = client.post("/api/verifications", headers=headers, files={"image": ("a.jpg", CLEAR)})
    return response.json()["verification_id"]


def flag(client, headers, number, reason=REASON):
    body = {"verification_id": number, "report_reason": reason}
    return client.post("/api/reports", headers=headers, json=body)


def test_flagging_creates_a_pending_report_and_keeps_the_check(client, monkeypatch):
    headers = headers_for(client)
    number = check(client, headers, monkeypatch)
    before = client.get(f"/api/verifications/{number}", headers=headers).json()
    response = flag(client, headers, number)
    assert response.status_code == 201
    assert response.json()["review_status"] == "PENDING"
    after = client.get(f"/api/verifications/{number}", headers=headers).json()
    assert [report["report_reason"] for report in after.pop("reports")] == [REASON]
    assert before.pop("reports") == []
    assert after == before
    assert client.get("/api/verifications/history", headers=headers).json()["items"][0]["flagged"]


def test_a_check_has_one_open_report_per_person(client, monkeypatch):
    headers = headers_for(client)
    number = check(client, headers, monkeypatch)
    first = flag(client, headers, number).json()["report_id"]
    again = flag(client, headers, number)
    assert (again.status_code, again.json()["code"]) == (409, "already_flagged")
    admin = headers_for(client, Role.ADMIN)
    client.patch(f"/api/admin/reports/{first}", headers=admin, json={"review_status": "RESOLVED"})
    assert flag(client, headers, number).status_code == 201


def test_nobody_can_flag_a_check_they_cannot_see(client, monkeypatch):
    number = check(client, headers_for(client), monkeypatch, fakes.GENUINE)
    add_user(email="other@test.example")
    other = sign_in(client, "other@test.example")
    pharmacist = headers_for(client, Role.PHARMACIST)
    for headers in (other, pharmacist):
        assert flag(client, headers, number).status_code == 404
    assert flag(client, other, 999).status_code == 404
    with Session(get_engine()) as session:
        assert session.scalar(select(FlaggedReport)) is None


def test_staff_can_add_a_note_to_someone_elses_suspicious_check(client, monkeypatch):
    consumer = headers_for(client)
    number = check(client, consumer, monkeypatch)
    pharmacist = headers_for(client, Role.PHARMACIST)
    assert flag(client, pharmacist, number, "Seen two more like this.").status_code == 201
    url = f"/api/verifications/{number}"
    assert len(client.get(url, headers=pharmacist).json()["reports"]) == 1
    assert client.get(url, headers=consumer).json()["reports"] == []


@pytest.mark.parametrize("reason", ["", "   ", "abc", "x" * 2001])
def test_a_report_needs_a_real_reason(client, monkeypatch, reason):
    headers = headers_for(client)
    assert flag(client, headers, check(client, headers, monkeypatch), reason).status_code == 422


def test_review_saves_who_what_why_and_when(client, monkeypatch):
    consumer = headers_for(client)
    number = check(client, consumer, monkeypatch)
    report_id = flag(client, consumer, number).json()["report_id"]
    admin_id = add_user(Role.ADMIN)
    admin = sign_in(client, "admin@test.example")

    (waiting,) = client.get("/api/admin/reports?review_status=PENDING", headers=admin).json()[
        "items"
    ]
    assert waiting["verification_status"] == "SUSPICIOUS"
    assert waiting["ocr_batch_number"] == "SMP2401A"
    assert waiting["reporter_role"] == "CONSUMER"
    assert waiting["reviewed_at"] is None

    response = client.patch(
        f"/api/admin/reports/{report_id}",
        headers=admin,
        json={"review_status": "RESOLVED", "admin_remarks": " Maker contacted. "},
    )
    assert response.status_code == 200
    body = response.json()
    assert (body["review_status"], body["admin_remarks"]) == ("RESOLVED", "Maker contacted.")
    assert (body["reviewed_by"], body["reviewer_name"]) == (admin_id, "Test User")
    assert body["reviewed_at"]
    with Session(get_engine()) as session:
        saved = session.get(FlaggedReport, report_id)
        assert saved.reviewed_by == admin_id
        assert saved.reviewed_at is not None
        assert session.get(Verification, number).verification_status == "SUSPICIOUS"
    assert (
        client.get("/api/admin/reports?review_status=PENDING", headers=admin).json()["total"] == 0
    )
    mine = client.get("/api/reports", headers=consumer).json()
    assert mine["items"][0]["admin_remarks"] == "Maker contacted."
    assert "reviewed_by" not in mine["items"][0]


def test_a_status_change_keeps_earlier_remarks(client, monkeypatch):
    consumer = headers_for(client)
    number = flag(client, consumer, check(client, consumer, monkeypatch)).json()["report_id"]
    admin, url = headers_for(client, Role.ADMIN), f"/api/admin/reports/{number}"
    first = {"review_status": "UNDER_REVIEW", "admin_remarks": "Asked the maker."}
    client.patch(url, headers=admin, json=first)
    body = client.patch(url, headers=admin, json={"review_status": "DISMISSED"}).json()
    assert (body["review_status"], body["admin_remarks"]) == ("DISMISSED", "Asked the maker.")


def test_bad_reviews_are_refused(client, monkeypatch):
    admin = headers_for(client, Role.ADMIN)
    number = flag(client, admin, check(client, admin, monkeypatch)).json()["report_id"]
    url = f"/api/admin/reports/{number}"
    assert client.patch(url, headers=admin, json={"review_status": "PENDING"}).status_code == 422
    assert client.patch(url, headers=admin, json={"review_status": "DONE"}).status_code == 422
    missing = client.patch(
        "/api/admin/reports/999", headers=admin, json={"review_status": "RESOLVED"}
    )
    assert missing.status_code == 404


def test_my_reports_shows_only_mine(client, monkeypatch):
    consumer, pharmacist = headers_for(client), headers_for(client, Role.PHARMACIST)
    number = check(client, consumer, monkeypatch)
    flag(client, consumer, number)
    flag(client, pharmacist, number, "A note from the pharmacy.")
    body = client.get("/api/reports", headers=consumer).json()
    assert (body["total"], body["items"][0]["report_reason"]) == (1, REASON)
