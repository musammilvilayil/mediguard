from pathlib import Path

import pytest
import sample_images as s
from app.config import get_settings
from app.database.connection import get_engine
from app.database.models import Role, User, Verification, VerificationDetail, VerificationStatus
from helpers import add_user, headers_for, sign_in
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

PHOTO = s.package_photo(0, 1000, 750)  # small, to keep the tests quick
CLEAR = s.to_bytes(PHOTO)
BLURRY = s.to_bytes(s.blurred(PHOTO))


def _upload(client, headers, data=CLEAR, name="box.jpg", kind="image/jpeg"):
    return client.post("/api/verifications", headers=headers, files={"image": (name, data, kind)})


def _stored() -> list[Path]:
    folder = get_settings().storage_dir
    return list(folder.iterdir()) if folder.exists() else []


def _rows(model) -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(model))


def _set_status(status: VerificationStatus) -> None:
    with Session(get_engine()) as session, session.begin():
        session.scalar(select(Verification)).verification_status = status


def test_photo_without_any_text_is_saved_as_unable_to_verify(client):
    response = _upload(client, headers_for(client))
    body = response.json()
    assert response.status_code == 201
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert body["quality"]["usable"] is True
    assert "could not be read" in body["explanation"]
    assert body["disclaimer"]
    assert body["is_owner"] is True
    assert body["database_match"] is None
    assert _rows(Verification) == _rows(VerificationDetail) == len(_stored()) == 1


def test_blurry_photo_gives_unable_to_verify_and_a_tip(client):
    body = _upload(client, headers_for(client), BLURRY).json()
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    # Since the addendum (X2) it is read all the same, but nothing can be read from this one.
    assert body["quality"]["issues"][0]["code"] == "blurry"
    assert "Hold the phone still" in body["quality"]["issues"][0]["tip"]
    assert body["quality"]["score"] == 70
    assert "blurry" in body["explanation"]


def test_saved_result_reads_back_the_same(client):
    headers = headers_for(client)
    created = _upload(client, headers).json()
    again = client.get(f"/api/verifications/{created['verification_id']}", headers=headers)
    assert again.json() == created


@pytest.mark.parametrize("role", list(Role))
def test_every_signed_in_role_can_upload(client, role):
    assert _upload(client, headers_for(client, role)).status_code == 201


def test_signed_out_visitors_cannot_open_other_checks(client):
    """Before the addendum (X0) they could do nothing. Now they can check, but not look around."""
    _upload(client, headers_for(client))
    assert _upload(client, {}).status_code == 201
    for number in (1, 2):
        assert client.get(f"/api/verifications/{number}").status_code == 404
        assert client.get(f"/api/verifications/{number}/image").status_code == 404
    assert client.get("/api/verifications/history").status_code == 401
    assert client.get("/api/verifications/export").status_code == 401


@pytest.mark.parametrize(
    "name", ["../../evil.jpg", "C:\\Windows\\evil.jpg", "box.php", "a" * 300 + ".jpg"]
)
def test_the_senders_file_name_is_never_used(client, name):
    assert _upload(client, headers_for(client), name=name).status_code == 201
    (stored,) = _stored()
    assert len(stored.stem) == 32
    assert stored.suffix == ".jpg"


@pytest.mark.parametrize(
    ("data", "status", "code"),
    [
        (b"not a photo", 415, "unsupported_file_type"),
        (b"", 422, "empty_file"),
        (CLEAR[: len(CLEAR) // 2], 422, "unreadable_image"),
    ],
)
def test_refused_files_leave_nothing_behind(client, data, status, code):
    response = _upload(client, headers_for(client), data)
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert _rows(Verification) == 0
    assert _stored() == []


def test_size_limit_covers_both_the_request_and_the_photo(client):
    limit = get_settings().max_upload_bytes
    headers = headers_for(client)
    for size in (limit + 1, limit + 10_000_000):
        response = _upload(client, headers, b"\xff" * size)
        assert (response.status_code, response.json()["code"]) == (413, "file_too_large")


def test_a_request_that_hides_its_size_is_refused(client):
    response = client.post("/api/verifications", headers=headers_for(client), content=iter([b"x"]))
    assert response.status_code == 411


def test_missing_photo_is_a_clear_error(client):
    response = client.post("/api/verifications", headers=headers_for(client))
    assert response.status_code == 422
    assert response.json()["fields"][0]["field"] == "image"


def test_owner_gets_the_photo_with_private_headers(client):
    headers = headers_for(client)
    url = _upload(client, headers).json()["image_url"]
    response = client.get(url, headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content == _stored()[0].read_bytes()


def test_photos_cannot_be_reached_by_file_name(client):
    headers = headers_for(client)
    _upload(client, headers)
    name = _stored()[0].name
    for url in (f"/{name}", f"/uploads/{name}", f"/storage/uploads/{name}", f"/api/uploads/{name}"):
        assert client.get(url, headers=headers).status_code == 404


def test_another_consumer_sees_the_same_answer_as_for_a_missing_id(client):
    _upload(client, headers_for(client))
    _set_status(VerificationStatus.SUSPICIOUS)
    add_user(email="other@test.example")
    other = sign_in(client, "other@test.example")
    for url in ("/api/verifications/1", "/api/verifications/1/image"):
        hidden = client.get(url, headers=other)
        missing = client.get(url.replace("1", "999"), headers=other)
        assert hidden.status_code == missing.status_code == 404
        assert hidden.json() == missing.json()


@pytest.mark.parametrize(
    ("role", "status", "expected"),
    [
        (Role.PHARMACIST, VerificationStatus.SUSPICIOUS, 200),
        (Role.PHARMACIST, VerificationStatus.UNABLE_TO_VERIFY, 404),
        (Role.HEALTHCARE_PROFESSIONAL, VerificationStatus.SUSPICIOUS, 200),
        (Role.HEALTHCARE_PROFESSIONAL, VerificationStatus.APPEARS_GENUINE, 404),
        (Role.ADMIN, VerificationStatus.UNABLE_TO_VERIFY, 200),
    ],
)
def test_staff_access_to_other_peoples_checks(client, role, status, expected):
    _upload(client, headers_for(client))
    _set_status(status)
    staff = headers_for(client, role)
    assert client.get("/api/verifications/1", headers=staff).status_code == expected
    assert client.get("/api/verifications/1/image", headers=staff).status_code == expected


def test_a_tampered_path_cannot_leave_the_upload_folder(client, tmp_path):
    headers = headers_for(client)
    _upload(client, headers)
    (tmp_path / "secret.jpg").write_bytes(b"private")
    with Session(get_engine()) as session, session.begin():
        session.scalar(select(Verification)).image_path = "../secret.jpg"
    response = client.get("/api/verifications/1/image", headers=headers)
    assert (response.status_code, response.json()["code"]) == (404, "image_not_found")


def test_database_failure_while_saving_is_retryable_and_leaves_no_photo(client, monkeypatch):
    headers = headers_for(client)

    def fail(_session):
        raise OperationalError("INSERT", {}, Exception("server has gone away"))

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail)
        response = _upload(client, headers)
    assert response.status_code == 503
    assert response.json()["retryable"] is True
    assert "verification_status" not in response.json()
    assert _stored() == []
    assert _rows(Verification) == 0
    assert _rows(User) == 1


def test_full_disk_is_retryable_and_saves_no_result(client, monkeypatch):
    headers = headers_for(client)

    def fail(_path, _data):
        raise OSError("No space left on device")

    monkeypatch.setattr(Path, "write_bytes", fail)
    response = _upload(client, headers)
    assert (response.status_code, response.json()["code"]) == (503, "storage_unavailable")
    assert response.json()["retryable"] is True
    assert _rows(Verification) == 0
