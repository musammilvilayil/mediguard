"""The seven workflows of the specification (chapter 17), from the first request to the last, on
all the records that MediGuard comes with. Only reading the photo is replaced."""

import io

import fakes
import numpy as np
import pytest
import zxingcpp
from app.database.connection import get_engine
from app.models import AuditEvent, Medicine, PriceRecord, QrScan, Role
from helpers import PASSWORD, headers_for, sign_in
from openpyxl import Workbook
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_pipeline_api import CLEAR

pytestmark = pytest.mark.usefixtures("reference_data")
GTIN = "09520000000011"  # Samplomol 500


def staff(client, name: str) -> dict[str, str]:
    accounts = {
        a["email"].split("@")[0]: a for a in client.get("/api/features").json()["demo_accounts"]
    }
    return sign_in(client, accounts[name]["email"], accounts[name]["password"])


def get(client, url: str, headers=None, **params):
    response = client.get(f"/api{url}", params=params, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def send(client, method: str, url: str, headers=None, code: int = 200, **body):
    response = client.request(method, f"/api{url}", json=body, headers=headers or {})
    assert response.status_code == code, response.text
    return response.json() if response.content else None


def check(client, monkeypatch, says, headers=None) -> dict:
    fakes.package_says(monkeypatch, *says)
    files = {"image": ("package.jpg", CLEAR)}
    response = client.post("/api/verifications", files=files, headers=headers or {})
    assert response.status_code == 201, response.text
    return response.json()


def code_photo(text: str, **options) -> bytes:
    """A photo of a code, with white around it."""
    drawn = zxingcpp.create_barcode(text, zxingcpp.BarcodeFormat.DataMatrix, **options)
    code = np.array(drawn.to_image(scale=8))
    photo = np.full((code.shape[0] + 200, code.shape[1] + 200), 255, np.uint8)
    photo[100:-100, 100:-100] = code
    buffer = io.BytesIO()
    Image.fromarray(photo).convert("RGB").save(buffer, "PNG")
    return buffer.getvalue()


# --- 1. AI verification ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("says", "status"),
    [
        (fakes.GENUINE, "APPEARS_GENUINE"),
        (fakes.WRONG_DATE, "SUSPICIOUS"),
        (fakes.UNKNOWN_BATCH, "UNABLE_TO_VERIFY"),
    ],
)
def test_a_guest_checks_a_package(client, monkeypatch, says, status):
    body = check(client, monkeypatch, says)
    assert body["verification_status"] == status
    mine = {"X-Check-Pass": body["access_pass"]}
    assert get(client, f"/verifications/{body['verification_id']}", mine)["is_owner"]
    # The catalogue of real products must not change what a check says.
    assert body["ocr_medicine_name"] == "Samplomol 500"


# --- 2. QR scanner --------------------------------------------------------------------


def scan(client, content: str, headers=None) -> dict:
    return send(client, "POST", "/qr/scans", headers, 201, content=content)


def test_a_guest_scans_a_registered_code_from_a_photo(client):
    photo = code_photo(f"(01){GTIN}(17)280229(10)SMP2401A(21)DEMO0001", gs1=True)
    response = client.post("/api/qr/scans/image", files={"image": ("code.png", photo)})
    body = response.json()
    assert response.status_code == 201, body
    assert body["scan_status"] == "VERIFIED_INFORMATION"
    assert body["medicine"]["medicine_name"] == "Samplomol 500"
    assert body["medicine"]["ingredients"] == [{"name": "Paracetamol", "strength": "500 mg"}]
    assert body["batch"]["expiry_date"] == "2028-02-29"
    assert "does not prove" in body["note"]
    assert (body["reference"], body["can_report"]) == (None, False)


@pytest.mark.parametrize(
    ("content", "status"),
    [
        (f"(01){GTIN}(17)300131(10)SMP2401A", "INFORMATION_MISMATCH"),
        (f"(01){GTIN}(10)NOBATCH1", "UNREGISTERED_CODE"),
        (f"(01){GTIN}(10)SMP2401A(21)OTHER99", "UNREGISTERED_CODE"),
        ("(01)08901234567890(10)A1", "UNREGISTERED_CODE"),
        ("Brand Name: Samplomol 500; Batch No: SMP2401A; Exp: 02/2028", "VERIFIED_INFORMATION"),
        ("Brand Name: Samplomol 500; Batch No: SMP2401A; Exp: 02/2031", "INFORMATION_MISMATCH"),
        ("MEDIGUARD-SAMPLE-DEMOXIL-250", "VERIFIED_INFORMATION"),
        ("https://shop.example/offer?user=42", "UNABLE_TO_VERIFY"),
    ],
)
def test_what_a_code_is_compared_with(client, content, status):
    body = scan(client, content)
    assert body["scan_status"] == status
    assert body["reasons"]


def test_a_code_about_something_else_is_not_stored(client):
    scan(client, "WIFI:S:home;P:secret;;")
    with Session(get_engine()) as db:
        saved = db.scalar(select(QrScan))
        assert (saved.content, saved.content_format) == (None, "OTHER")


def test_a_photo_without_a_code_says_so(client):
    response = client.post("/api/qr/scans/image", files={"image": ("a.jpg", CLEAR)})
    assert (response.status_code, response.json()["code"]) == (422, "no_code_found")


def test_a_professional_reports_a_difference_and_an_admin_answers(client):
    clinician, admin = staff(client, "clinician"), staff(client, "admin")
    body = scan(client, f"(01){GTIN}(17)300131(10)SMP2401A(21)DEMO0001", clinician)
    assert body["reference"]["batch_reference"] == "SAMPLE-REF-0001"
    url = f"/qr/scans/{body['scan_id']}/report"
    note = "The box says 02/2028."
    send(client, "POST", url, clinician, discrepancy_note=note)
    send(client, "POST", url, headers_for(client), 403, discrepancy_note=note)
    waiting = get(client, "/admin/qr-scans", admin, reported=True)
    assert waiting["items"][0]["discrepancy_note"] == note
    answer = {"review_status": "RESOLVED", "admin_remarks": "Misprint."}
    send(client, "PATCH", f"/admin/qr-scans/{body['scan_id']}", admin, **answer)
    assert get(client, "/qr/scans/mine", clinician)["items"][0]["admin_remarks"] == "Misprint."


# --- 3. Medicine search -------------------------------------------------------------------


@pytest.mark.parametrize("q", ["parac", "Dolo", "acetaminophen 650", "paracetamol 500"])
def test_part_of_any_name_finds_medicines(client, q):
    body = get(client, "/medicines", q=q)
    assert body["total"] > 0
    assert all(
        "paracetamol" in f"{m['generic_name']} {m['medicine_name']}".lower() for m in body["items"]
    )


def test_suggestions_while_typing(client):
    found = get(client, "/medicines/suggestions", q="metf")
    assert found[0]["text"].lower().startswith("metf")
    assert client.get("/api/medicines/suggestions", params={"q": "m"}).status_code == 422


def test_a_medicine_page_names_the_source_of_everything(client):
    number = get(client, "/medicines", q="metformin")["items"][0]["medicine_id"]
    page = get(client, f"/medicines/{number}")
    assert page["ingredients"][0]["name"].startswith("Metformin")
    assert page["source"]["name"]
    text = page["information"][0]
    assert (text["basis"], text["jurisdiction"]) == ("APPROVED_LABEL", "United States")
    assert text["uses"]
    assert text["source_url"].startswith("https://")
    assert "price" not in str(page.keys())  # prices are only shown after a check
    assert client.get("/api/medicines/999999").status_code == 404


def test_searches_are_counted_without_the_words(client):
    get(client, "/medicines", q="metformin")
    with Session(get_engine()) as db:
        event = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "medicines_searched"))
        assert event.event_data == {"section": "general", "found": True}


# --- 4. Rare-disease medicines --------------------------------------------------------------


def test_the_rare_disease_section_lists_medicines_not_diseases(client):
    assert get(client, "/rare-medicines")["total"] == 56
    assert get(client, "/rare-medicines", q="nusinersen")["items"][0]["medicine_name"] == "Spinraza"
    assert get(client, "/rare-medicines", q="Gaucher disease")["total"] == 0


def test_filters_by_country_and_status(client):
    approved = get(client, "/rare-medicines", country="IN", status="APPROVED_IN_COUNTRY")
    assert 0 < approved["total"] < 56
    assert all(m["approvals"]["IN"] == "APPROVED_IN_COUNTRY" for m in approved["items"])
    assert get(client, "/rare-medicines", status="SUPPLY_CONFIRMED")["total"] == 0
    # In a trial in India, which is not an approval.
    studied = get(client, "/rare-medicines", country="IN", status="INVESTIGATIONAL")["items"]
    fabry = next(m for m in studied if m["generic_name"] == "Agalsidase alfa")
    trials = get(client, f"/rare-medicines/{fabry['medicine_id']}")["trials"]
    assert "India" in trials[0]["countries"] and trials[0]["source"]["code"] == "CTGOV"
    assert trials[0]["source_url"].endswith(trials[0]["trial_number"])
    filters = get(client, "/rare-medicines/filters")
    assert {c["code"] for c in filters["countries"]} == {"IN", "US", "EU"}
    maker = filters["manufacturers"][0]
    assert get(client, "/rare-medicines", manufacturer=maker)["total"] > 0


def test_a_rare_medicine_keeps_approval_orphan_status_and_supply_apart(client):
    number = get(client, "/rare-medicines", q="Spinraza")["items"][0]["medicine_id"]
    page = get(client, f"/rare-medicines/{number}")
    assert page["india"]["country_code"] == "IN"
    assert {s["country_code"] for s in page["international"]} == {"US", "EU"}
    us = next(s for s in page["international"] if s["country_code"] == "US")
    assert (us["approval_status"], us["orphan_status"]) == (
        "APPROVED_IN_COUNTRY",
        "ORPHAN_DESIGNATED",
    )
    assert page["india_supply"]["supply_status"] == "SUPPLY_NOT_CONFIRMED"
    assert page["diseases"][0]["orpha"]


# --- 5. Price comparison ----------------------------------------------------------------------


def test_prices_after_a_check(client, monkeypatch):
    body = check(client, monkeypatch, fakes.GENUINE)
    url = f"/verifications/{body['verification_id']}/prices"
    assert client.get(f"/api{url}").status_code == 404  # somebody else
    prices = get(client, url, {"X-Check-Pass": body["access_pass"]})
    first, *others = prices["products"]
    assert prices["status"] == "compared"
    assert (first["medicine_name"], first["is_scanned"], first["is_demo"]) == (
        "Samplomol 500", True, True,
    )  # fmt: skip
    assert 5 <= len(prices["products"]) <= 10
    assert not any(p["is_scanned"] or p["is_demo"] for p in others)
    assert all(p["composition"] == first["composition"] for p in others)
    units = [float(p["price"]["unit_price"]) for p in prices["products"]]
    assert float(prices["lowest_unit_price"]) == min(units)
    assert float(prices["highest_unit_price"]) == max(units)
    assert all(p["price"]["source"]["name"] and p["price"]["effective_date"] for p in others)
    # The ceiling price stands apart, with its own source.
    assert prices["ceiling"]["unit_name"] == "tablet"
    assert any("not the same" in note for note in prices["notes"])


def test_a_real_brand_is_found_in_the_medicine_list(client, monkeypatch):
    with Session(get_engine()) as db:
        price = db.scalar(
            select(PriceRecord)
            .join(PriceRecord.medicine)
            .where(Medicine.medicine_name.like("Dolo%650%"))
        )
        name = price.medicine.medicine_name
    says = (name, "Paracetamol Tablets IP 650 mg", "BATCH QQ12345", "EXP 02/2028")
    body = check(client, monkeypatch, says)
    assert body["verification_status"] == "UNABLE_TO_VERIFY"  # there are no batch records
    prices = get(
        client,
        f"/verifications/{body['verification_id']}/prices",
        {"X-Check-Pass": body["access_pass"]},
    )
    assert prices["products"][0]["medicine_name"] == name
    assert prices["savings_per_pack"] is not None


def test_an_unknown_package_gets_no_invented_prices(client, monkeypatch):
    body = check(client, monkeypatch, ("Zzyzx Forte", "BATCH QQ12345", "EXP 02/2028"))
    url = f"/verifications/{body['verification_id']}/prices"
    prices = get(client, url, {"X-Check-Pass": body["access_pass"]})
    assert (prices["status"], prices["products"]) == ("not_identified", [])


def test_a_medicine_from_the_search_has_prices_and_two_suggestions(client):
    with Session(get_engine()) as db:
        prices = db.scalars(
            select(PriceRecord)
            .join(PriceRecord.medicine)
            .where(
                Medicine.generic_name == "Cetirizine hydrochloride",
                PriceRecord.is_current,
            )
        ).all()
        # Invented ones are never put beside real ones.
        real = [p for p in prices if p.unit_price and not p.medicine.is_demo]
        ranked = sorted(real, key=lambda p: p.unit_price)
        numbers = [p.medicine_id for p in ranked]
    assert len(numbers) > 3
    dearest = get(client, f"/medicines/{numbers[-1]}/prices")
    assert (dearest["status"], dearest["verification_id"]) == ("compared", None)
    assert dearest["products"][0]["medicine_id"] == numbers[-1]
    two = dearest["suggestions"]
    assert [s["medicine_id"] for s in two] == numbers[:2]
    assert all(float(s["saving_per_unit"]) > 0 for s in two)
    assert all(s["composition"] == dearest["products"][0]["composition"] for s in two)
    # The cheapest one gets the next two, and it is said that they cost more.
    cheapest = get(client, f"/medicines/{numbers[0]}/prices")
    assert [s["medicine_id"] for s in cheapest["suggestions"]] == numbers[1:3]
    assert all(float(s["saving_per_unit"]) <= 0 for s in cheapest["suggestions"])


def test_no_suggestion_is_made_up(client):
    with Session(get_engine()) as db:
        name = "Amoxycillin Capsules IP 500 mg"
        real = db.scalar(select(Medicine).where(Medicine.medicine_name == name)).medicine_id
        alone = db.scalar(select(Medicine).where(Medicine.formulation_key.is_(None))).medicine_id
    # The only other product is invented. It is in the comparison, but nobody may be sent to it.
    prices = get(client, f"/medicines/{real}/prices")
    assert [p["is_demo"] for p in prices["products"]] == [False, True]
    assert prices["suggestions"] == []
    prices = get(client, f"/medicines/{alone}/prices")
    assert (prices["status"], prices["suggestions"]) == ("formulation_unknown", [])
    assert client.get("/api/medicines/999999/prices").status_code == 404


# --- 6. Expert review ----------------------------------------------------------------------------

ANSWER = {
    "package_observations": "The expiry date is printed in another type.",
    "identified_discrepancies": "Expiry 02/2030 instead of 02/2028.",
    "professional_assessment": "The print does not fit this batch.",
    "recommendations": "Show the package to the pharmacy where it was bought.",
    "additional_remarks": None,
}


def notes(client, headers) -> list[str]:
    return [n["kind"] for n in reversed(get(client, "/notifications", headers)["items"])]


def test_expert_review_from_a_guest_check_to_the_answer(client, monkeypatch):
    body = check(client, monkeypatch, fakes.WRONG_DATE)
    number, own = body["verification_id"], {"X-Check-Pass": body["access_pass"]}
    assert (
        client.post(
            "/api/expert-reviews", json={"verification_id": number}, headers=own
        ).status_code
        == 401
    )

    # Registering goes on with the check that was already made.
    person = {"full_name": "Asha Rao", "email": "asha@test.example", "password": PASSWORD}
    token = send(client, "POST", "/auth/register", None, 201, **person)["access_token"]
    asha = {"Authorization": f"Bearer {token}"}
    send(client, "POST", "/expert-reviews", asha, 404, verification_id=number)  # without the pass
    asked = send(client, "POST", "/expert-reviews", asha | own, 201, verification_id=number)
    # It went straight to the clinician.
    assert (asked["review_number"], asked["status"]) == ("MR-1001", "ASSIGNED")
    again = send(client, "POST", "/expert-reviews", asha, 201, verification_id=number)
    assert again["review_number"] == "MR-1001"
    assert client.get(f"/api/verifications/{number}/image", headers=asha).status_code == 200

    # Nobody but this clinician sees it.
    clinician, second = (
        staff(client, "clinician"),
        headers_for(client, Role.HEALTHCARE_PROFESSIONAL),
    )
    admin, other = staff(client, "admin"), headers_for(client)
    one = "/expert-reviews/MR-1001"
    for headers in (second, other):
        assert client.get(f"/api{one}", headers=headers).status_code == 404
        assert client.get(f"/api/verifications/{number}/image", headers=headers).status_code == 404
    people = {
        p["full_name"]: p["user_id"]
        for p in get(client, "/admin/expert-reviews/professionals", admin)
    }
    assign = f"/admin{one}/assign"
    assert client.get(f"/api/verifications/{number}/image", headers=clinician).status_code == 200
    assert get(client, "/expert-reviews/counts", clinician)["pending"] == 1

    # Reassigning takes it away from the first one, together with the draft.
    send(client, "PUT", f"{one}/draft", clinician, package_observations="First look")
    assert get(client, one, asha)["response"] is None
    send(client, "POST", assign, admin, professional_id=people["Test User"])
    assert client.get(f"/api{one}", headers=clinician).status_code == 404
    seen = get(client, one, second)
    assert seen["response"] is None
    assert seen["consumer"]["email"] == "asha@test.example"
    assert seen["ai_report"]["analysis"]["ocr"]["lines"]

    started = send(client, "POST", f"{one}/start", second)
    assert (started["status"], started["can_answer"]) == ("IN_REVIEW", True)
    send(client, "POST", f"{one}/send", second, 422, package_observations="Only this")
    send(client, "POST", f"{one}/send", second, 422, verification_status="APPEARS_GENUINE")
    send(client, "POST", f"{one}/send", second, **ANSWER)
    send(client, "PUT", f"{one}/draft", second, 409, **ANSWER)

    answered = get(client, one, asha)
    assert answered["status"] == "RESPONSE_SENT"
    assert answered["professional_name"] == "Test User"
    assert {k: answered["response"][k] for k in ANSWER} == ANSWER
    assert answered["ai_report"]["verification_status"] == "SUSPICIOUS"
    assert get(client, f"/verifications/{number}", asha)["verification_status"] == "SUSPICIOUS"
    assert send(client, "POST", f"{one}/close", asha)["status"] == "CLOSED"
    assert notes(client, asha) == [
        "review_assigned", "review_started", "review_started", "review_answered", "review_closed",
    ]  # fmt: skip
    actions = [a["action"] for a in get(client, one, admin)["activity"]]
    assert actions == [
        "submitted", "assigned", "started", "reassigned", "started", "answered", "closed",
    ]  # fmt: skip
    assert get(client, "/expert-reviews/mine", other)["total"] == 0


def test_a_request_waits_until_there_is_a_clinician(client, monkeypatch):
    admin, consumer = staff(client, "admin"), headers_for(client)
    person = get(client, "/auth/me", staff(client, "clinician"))["user_id"]
    ways = f"/admin/users/{person}"
    send(client, "PATCH", ways, admin, is_active=False)
    number = check(client, monkeypatch, fakes.WRONG_DATE, consumer)["verification_id"]
    asked = send(client, "POST", "/expert-reviews", consumer, 201, verification_id=number)
    assert asked["status"] == "PENDING"
    send(client, "PATCH", ways, admin, is_active=True)
    one = f"/expert-reviews/{asked['review_number']}"
    assert get(client, one, consumer)["status"] == "ASSIGNED"

    # Someone who leaves does not keep it.
    second = headers_for(client, Role.HEALTHCARE_PROFESSIONAL)
    send(client, "PATCH", ways, admin, is_active=False)
    assert get(client, one, second)["can_answer"]


def test_two_clinicians_share_the_requests(client, monkeypatch):
    first, second = staff(client, "clinician"), headers_for(client, Role.HEALTHCARE_PROFESSIONAL)
    consumer = headers_for(client)
    for _ in range(4):
        number = check(client, monkeypatch, fakes.WRONG_DATE, consumer)["verification_id"]
        send(client, "POST", "/expert-reviews", consumer, 201, verification_id=number)
    assert [get(client, "/expert-reviews/counts", who)["total"] for who in (first, second)] == [
        2,
        2,
    ]


def test_only_suspicious_results_can_be_reviewed(client, monkeypatch):
    consumer = headers_for(client)
    number = check(client, monkeypatch, fakes.GENUINE, consumer)["verification_id"]
    send(client, "POST", "/expert-reviews", consumer, 409, verification_id=number)


def test_the_ai_report_of_a_request_cannot_be_changed(client, monkeypatch):
    from app.models import ExpertReviewRequest

    consumer = headers_for(client)
    number = check(client, monkeypatch, fakes.WRONG_DATE, consumer)["verification_id"]
    send(client, "POST", "/expert-reviews", consumer, 201, verification_id=number)
    with Session(get_engine()) as db:
        request = db.scalar(select(ExpertReviewRequest))
        with pytest.raises(ValueError, match="cannot be changed"):
            request.ai_report = {}


# --- 7. Administration -------------------------------------------------------------------------


def test_every_admin_page_is_closed_to_others(client):
    paths = client.get("/openapi.json").json()["paths"]
    closed = [(p, m) for p, ways in paths.items() for m in ways if p.startswith("/api/admin")]
    assert len(closed) > 40
    for headers in ({}, headers_for(client), staff(client, "clinician")):
        for path, method in closed:
            url = path.replace("{", "").replace("}", "")
            assert client.request(method, url, headers=headers).status_code in (401, 403), path


def test_an_admin_keeps_the_records_that_the_public_pages_show(client):
    admin = staff(client, "admin")
    demo = next(s for s in get(client, "/admin/sources", admin)["items"] if s["is_demo"])[
        "source_id"
    ]
    medicine = send(
        client, "POST", "/admin/medicines", admin, 201,
        medicine_name="Quincemol 500", manufacturer="SAMPLE Quince Labs",
        generic_name="Paracetamol", strength="500 mg", dosage_form="Tablet",
        release_type="Conventional", source_id=demo,
    )  # fmt: skip
    number = medicine["medicine_id"]
    assert (medicine["comparable"], medicine["route"]) == (True, "Oral")
    same = {"medicine_name": "quincemol 500", "manufacturer": "SAMPLE Quince Labs"}
    send(
        client,
        "POST",
        "/admin/medicines",
        admin,
        409,
        strength="500mg",
        dosage_form="tablet",
        **same,
    )
    send(client, "POST", f"/admin/medicines/{number}/batches", admin, 201, batch_number="QU1")
    code = send(
        client, "POST", "/admin/qr-codes", admin, 201,
        medicine_id=number, batch_number="QU1", gtin="09529999999993",
    )  # fmt: skip
    assert scan(client, code["gs1_text"])["scan_status"] == "VERIFIED_INFORMATION"
    price = {"price_type": "MRP", "medicine_id": number, "source_id": demo, "units_per_pack": 10}
    old = send(client, "POST", "/admin/prices", admin, 201, amount="21.50", **price)
    send(client, "POST", "/admin/prices", admin, 201, amount="24.00", **price)
    history = get(client, "/admin/prices", admin, q="Quincemol", state="history")
    assert [p["price_id"] for p in history["items"]] == [old["price_id"]]
    assert get(client, "/medicines", q="Quincemol")["total"] == 1
    kinds = {e["event_type"] for e in get(client, "/activity", admin)["items"]}
    assert {"medicine_added", "record_added", "batch_added"} <= kinds


def test_an_admin_keeps_the_rare_disease_list(client):
    admin = staff(client, "admin")
    source = get(client, "/admin/sources", admin, q="ORPHADATA")["items"][0]["source_id"]
    rare = send(
        client, "POST", "/admin/rare-medicines", admin, 201,
        medicine_name="Testirare", generic_name="Testirarib", manufacturer="SAMPLE Quince Labs",
        associated_diseases="Example disease (ORPHA:1)", source_id=source,
    )  # fmt: skip
    status = {"medicine_id": rare["medicine_id"], "country_code": "IN", "country_name": "India"}
    send(
        client, "POST", "/admin/country-status", admin, 201,
        approval_status="INVESTIGATIONAL", source_id=source, **status,
    )  # fmt: skip
    again = client.post(
        "/api/admin/country-status",
        json={"approval_status": "INVESTIGATIONAL", "source_id": source, **status},
        headers=admin,
    )
    assert again.status_code == 409
    found = get(client, "/rare-medicines", country="IN", status="INVESTIGATIONAL")
    assert "Testirare" in [m["medicine_name"] for m in found["items"]]


def workbook(*rows) -> bytes:
    book = Workbook()
    for row in rows:
        book.active.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


@pytest.mark.parametrize("kind", ["csv", "xlsx"])
def test_files_are_imported_row_by_row(client, kind):
    admin = staff(client, "admin")
    source = next(s for s in get(client, "/admin/sources", admin)["items"] if s["is_demo"])
    rows = (
        ("Medicine Name", "manufacturer", "generic_name", "strength", "mrp", "effective_date"),
        ("Importol 5", "SAMPLE Quince Labs", "Cetirizine", "5 mg", 12.5, "2026-12-01"),
        ("Importol 10", "SAMPLE Quince Labs", "Cetirizine", "10 mg", -3, "2026-12-01"),
        ("Importol 15", "", "Cetirizine", "15 mg", 9, "2026-12-01"),
    )
    content = (
        "\n".join(",".join(map(str, row)) for row in rows).encode()
        if kind == "csv"
        else workbook(*rows)
    )

    def load():
        return client.post(
            "/api/admin/imports",
            files={"file": (f"prices.{kind}", content)},
            data={"dataset": "medicines", "source_id": source["source_id"]},
            headers=admin,
        ).json()

    first = load()
    assert (first["rows_added"], first["rows_rejected"], first["status"]) == (1, 2, "PARTIAL")
    assert first["problems"][0].startswith("Row 3: mrp")
    assert first["problems"][1] == "Row 4: manufacturer is empty."
    assert load()["rows_updated"] == 1  # the same file again adds nothing
    assert get(client, "/admin/prices", admin, q="Importol")["total"] == 1


def test_damaged_files_are_refused(client):
    admin = staff(client, "admin")
    for name, content in (("a.xlsx", b"not a workbook"), ("a.exe", b"x"), ("a.csv", b"")):
        response = client.post(
            "/api/admin/imports",
            files={"file": (name, content)},
            data={"dataset": "medicines", "source_id": 1},
            headers=admin,
        )
        assert response.status_code == 422, name


def test_analytics_count_every_part(client, monkeypatch):
    body = check(client, monkeypatch, fakes.GENUINE)
    mine = {"X-Check-Pass": body["access_pass"]}
    get(client, f"/verifications/{body['verification_id']}/prices", mine)
    scan(client, "x")
    get(client, "/medicines", q="zzzz")
    numbers = get(client, "/admin/analytics", staff(client, "admin"), days=7)
    assert numbers["totals"] == {
        "verifications": 1, "qr_scans": 1, "medicine_searches": 1, "price_comparisons": 1,
        "expert_reviews": 0,
    }  # fmt: skip
    assert numbers["daily"][-1]["verifications"] == 1
    assert numbers["searches"]["without_result"] == 1
    assert numbers["users"]["signed_in"] == 1
