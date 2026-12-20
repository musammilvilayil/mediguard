"""Whole checks through the API, with a fake text reader."""

import threading
from datetime import date
from io import BytesIO

import fakes
import numpy as np
import pytest
import sample_images as s
from app.config import get_settings
from app.database.connection import get_engine
from app.database.models import Role, Verification
from app.database.seed import seed_reference_data
from app.services import classifier, detection, ocr, verification
from app.services.classifier import ClassifierResult
from app.services.detection import DetectionResult
from helpers import add_user, headers_for, sign_in
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

PHOTO = s.package_photo(0, 1000, 750)  # small, to keep the tests quick
CLEAR = s.to_bytes(PHOTO)
BLURRY = s.to_bytes(s.blurred(PHOTO))


@pytest.fixture(autouse=True)
def _reference_data():
    with Session(get_engine()) as session, session.begin():
        seed_reference_data(session)


def check(client, headers, data=CLEAR) -> dict:
    response = client.post("/api/verifications", headers=headers, files={"image": ("a.jpg", data)})
    assert response.status_code == 201, response.text
    return response.json()


def _saved_checks() -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(Verification))


@pytest.mark.parametrize(
    ("text", "status", "database_match"),
    [
        (fakes.GENUINE, "APPEARS_GENUINE", True),
        (fakes.WRONG_DATE, "SUSPICIOUS", False),
        (fakes.WRONG_BATCH, "SUSPICIOUS", False),
        (fakes.UNKNOWN_BATCH, "UNABLE_TO_VERIFY", None),
    ],
)
def test_outcomes(client, monkeypatch, text, status, database_match):
    fakes.package_says(monkeypatch, *text)
    body = check(client, headers_for(client))
    assert body["verification_status"] == status
    assert body["database_match"] is database_match
    assert [field["field"] for field in body["fields"]] == [
        "medicine_name",
        "batch_number",
        "manufacturing_date",
        "expiry_date",
    ]


def test_everything_read_is_returned_and_saved(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    headers = headers_for(client)
    body = check(client, headers)
    assert body["ocr_medicine_name"] == "Samplomol 500"
    assert body["ocr_batch_number"] == "SMP2401A"
    assert body["ocr_manufacturing_date"] == "2025-03-01"
    assert body["ocr_expiry_date"] == "2028-02-29"
    assert (
        client.get(f"/api/verifications/{body['verification_id']}", headers=headers).json() == body
    )
    with Session(get_engine()) as session:
        saved = session.scalar(select(Verification))
        assert saved.batch_id is not None
        assert saved.details.ocr_expiry_date == date(2028, 2, 29)


def test_batch_is_linked_only_when_it_matches(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.WRONG_BATCH)
    check(client, headers_for(client))
    with Session(get_engine()) as session:
        assert session.scalar(select(Verification)).batch_id is None


def test_missing_models_are_reported_not_hidden(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    body = check(client, headers_for(client))
    assert body["steps"]["detection"] == body["steps"]["cnn"] == "not_available"
    assert body["cnn_available"] is False
    assert body["cnn_score"] is None
    assert body["yolo_detected"] is False
    assert any("visual model is not available" in text for text in body["warnings"])


def test_visual_score_is_saved_and_can_hold_back_genuine(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    result = ClassifierResult(True, 0.9312, "efficientnet_b0", "1")
    monkeypatch.setattr(classifier, "classify", lambda *_args: result)
    body = check(client, headers_for(client))
    assert (body["verification_status"], body["cnn_score"]) == ("UNABLE_TO_VERIFY", 0.9312)
    assert "not the probability" in body["cnn_meaning"]


def test_a_photo_without_contrast_is_not_read_at_all(client, monkeypatch):
    """Was about blurry photos. The addendum (X2) has those read, only with fewer points."""
    fakes.text_reader_breaks(monkeypatch)
    body = check(client, headers_for(client), s.to_bytes(s.darkened(PHOTO, 0.1)))
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert body["steps"]["ocr"] == body["steps"]["matching"] == "skipped"
    assert body["fields"] == []
    assert body["quality"]["issues"][0]["tip"]


def test_a_difference_in_a_blurry_photo_may_be_a_reading_error(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.WRONG_DATE)
    body = check(client, headers_for(client), BLURRY)
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert "may be a reading error" in body["explanation"]
    assert any(issue.startswith("Expiry date:") for issue in body["issues"])


def test_a_blurry_photo_never_appears_genuine(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    body = check(client, headers_for(client), BLURRY)
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert "the photo is blurry" in body["explanation"]
    assert "Hold the phone still" in body["quality"]["issues"][0]["tip"]


def test_trained_detector_finding_no_package_ends_the_check(client, monkeypatch):
    fakes.text_reader_breaks(monkeypatch)
    monkeypatch.setattr(detection, "detect_package", lambda *_a: DetectionResult("custom", None))
    body = check(client, headers_for(client))
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert "No medicine package was found" in body["explanation"]


def test_incomplete_text_is_kept_and_never_counts_as_a_mismatch(client, monkeypatch):
    fakes.package_says(monkeypatch, "Samplomol 500", "BATCH SMP2401A")
    body = check(client, headers_for(client))
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert body["ocr_batch_number"] == "SMP2401A"
    assert "conflicting" not in {field["status"] for field in body["fields"]}


def test_a_second_closer_look_fills_in_missing_fields(client, monkeypatch):
    looks = [fakes.lines("Samplomol 500"), fakes.lines("x", "BATCH SMP2401A", "EXP 02/2028")]
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", lambda _pixels: looks.pop(0))
    body = check(client, headers_for(client))
    assert body["verification_status"] == "APPEARS_GENUINE"
    assert looks == []


def test_a_complete_first_look_is_not_repeated(client, monkeypatch):
    looks = [fakes.lines(*fakes.GENUINE)]
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", lambda _pixels: looks.pop(0))
    assert check(client, headers_for(client))["verification_status"] == "APPEARS_GENUINE"


def test_a_broken_model_is_a_retryable_error_and_saves_nothing(client, monkeypatch):
    headers = headers_for(client)
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    check(client, headers)
    fakes.text_reader_breaks(monkeypatch)
    response = client.post("/api/verifications", headers=headers, files={"image": ("a.jpg", CLEAR)})
    assert response.status_code == 503
    assert response.json()["code"] == "analysis_unavailable"
    assert response.json()["retryable"] is True
    assert "verification_status" not in response.json()
    assert "SMP2401A" not in response.text
    assert client.get("/api/verifications/history", headers=headers).json()["total"] == 1


def test_too_many_photos_at_once_is_a_retryable_error(client, monkeypatch):
    headers = headers_for(client)
    monkeypatch.setenv("PROCESSING_WAIT_SECONDS", "0")
    get_settings.cache_clear()
    with verification._turn:
        response = client.post(
            "/api/verifications", headers=headers, files={"image": ("a.jpg", CLEAR)}
        )
    assert (response.status_code, response.json()["code"]) == (503, "busy")
    assert check(client, headers)  # the turn was given back


def test_uploads_at_the_same_time_take_turns(monkeypatch):
    running, most = 0, 0

    def slow(_pixels):
        nonlocal running, most
        running += 1
        most = max(most, running)
        threading.Event().wait(0.05)
        running -= 1
        return []

    monkeypatch.setitem(ocr.ENGINES, "rapidocr", slow)
    settings = get_settings()

    def work():
        with verification._one_at_a_time(settings):
            ocr.read_package(np.zeros((9, 9, 3), np.uint8), settings)

    threads = [threading.Thread(target=work) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert most == 1


@pytest.mark.parametrize(
    ("role", "sees_details"),
    [
        (Role.CONSUMER, False),
        (Role.PHARMACIST, False),
        (Role.HEALTHCARE_PROFESSIONAL, True),
        (Role.ADMIN, True),
    ],
)
def test_detailed_analysis_is_for_clinicians_and_admins(client, monkeypatch, role, sees_details):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    analysis = check(client, headers_for(client, role))["analysis"]
    assert (analysis is not None) is sees_details
    if sees_details:
        assert analysis["ocr"]["lines"][0] == {"text": "Samplomol 500", "confidence": 0.97}
        assert analysis["detection"]["method"] == "opencv"
        assert set(analysis["timings_ms"]) >= {"quality", "ocr", "matching"}


# --- History --------------------------------------------------------------------


@pytest.fixture
def two_people(client, monkeypatch):
    """The consumer has one of each result; another consumer has one suspicious check."""
    consumer = headers_for(client)
    for text in (fakes.GENUINE, fakes.WRONG_DATE, fakes.UNKNOWN_BATCH):
        fakes.package_says(monkeypatch, *text)
        check(client, consumer)
    add_user(email="other@test.example")
    other = sign_in(client, "other@test.example")
    fakes.package_says(monkeypatch, "Demoxil 250", "BATCH DMX2511", "EXP 01/2030")
    check(client, other)
    return consumer, other


def _history(client, headers, **params):
    response = client.get("/api/verifications/history", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_history_is_private_and_newest_first(client, two_people):
    consumer, other = two_people
    mine = _history(client, consumer)
    assert mine["total"] == 3
    assert [item["verification_id"] for item in mine["items"]] == [3, 2, 1]
    assert _history(client, other)["total"] == 1


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"status": "SUSPICIOUS"}, 1),
        ({"q": "samplomol"}, 3),
        ({"q": "zzz"}, 1),
        ({"q": "%"}, 0),
        ({"q": "demoxil"}, 0),
        ({"date_from": "2020-01-01", "date_to": "2099-01-01"}, 3),
        ({"date_to": "2020-01-01"}, 0),
        ({"flagged": "true"}, 0),
        ({"flagged": "false"}, 3),
        ({"limit": 2, "offset": 2}, 3),
    ],
)
def test_history_search_and_filters(client, two_people, params, expected):
    assert _history(client, two_people[0], **params)["total"] == expected


@pytest.mark.parametrize(
    ("role", "scope", "total"),
    [
        (Role.CONSUMER, "suspicious", None),
        (Role.CONSUMER, "all", None),
        (Role.PHARMACIST, "suspicious", 2),
        (Role.PHARMACIST, "all", None),
        (Role.HEALTHCARE_PROFESSIONAL, "suspicious", 2),
        (Role.HEALTHCARE_PROFESSIONAL, "all", None),
        (Role.ADMIN, "all", 4),
        (Role.ADMIN, "suspicious", 2),
    ],
)
def test_who_can_see_other_peoples_checks(client, two_people, role, scope, total):
    headers = two_people[0] if role is Role.CONSUMER else headers_for(client, role)
    response = client.get("/api/verifications/history", headers=headers, params={"scope": scope})
    if total is None:
        assert response.status_code == 403
    else:
        assert response.json()["total"] == total


def test_unknown_filter_values_are_refused(client):
    headers = headers_for(client)
    for params in ({"status": "FAKE"}, {"scope": "everyone"}, {"limit": 1000}):
        url = "/api/verifications/history"
        assert client.get(url, headers=headers, params=params).status_code == 422


# --- What the website shows on the photo, and while waiting -------------------------------


def test_each_detail_says_where_it_is_in_the_photo(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    fields = {
        field["field"]: field["area"] for field in check(client, headers_for(client))["fields"]
    }
    assert fields["medicine_name"][0] == [0.0, 0.0]
    for area in fields.values():
        assert len(area) == 4
        assert all(0 <= share <= 1 for corner in area for share in corner)
    made, expires = fields["manufacturing_date"], fields["expiry_date"]
    assert made[1][0] < expires[0][0]  # printed on one line, marked separately


def test_progress_follows_the_check_and_is_private(client, monkeypatch):
    headers, key = headers_for(client), "a-random-key-0123456789"
    add_user(email="other@test.example")
    other = sign_in(client, "other@test.example")
    url, seen = f"/api/verifications/progress/{key}", {}

    def look(_pixels):
        seen["mine"] = client.get(url, headers=headers).json()
        seen["theirs"] = client.get(url, headers=other).json()
        seen["anonymous"] = client.get(url).json()
        return fakes.lines(*fakes.GENUINE)

    monkeypatch.setitem(ocr.ENGINES, "rapidocr", look)
    files = {"image": ("a.jpg", CLEAR)}
    sent = {**headers, "X-Check-Key": key}
    assert client.post("/api/verifications", headers=sent, files=files).status_code == 201
    assert seen == {"mine": {"step": "ocr"}, "theirs": {"step": None}, "anonymous": {"step": None}}
    assert client.get(url, headers=headers).json() == {"step": None}
    # The addendum (X0) lets people check without an account. They see only their own steps.
    assert client.get(url).json() == {"step": None}


def test_small_photos_are_small_and_follow_the_same_access_rules(client, monkeypatch):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    headers = headers_for(client)
    url = check(client, headers)["image_url"] + "?small=true"
    response = client.get(url, headers=headers)
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "private, no-store"
    with Image.open(BytesIO(response.content)) as small:
        assert max(small.size) == 320
    assert client.get(url, headers=headers_for(client, Role.PHARMACIST)).status_code == 404
