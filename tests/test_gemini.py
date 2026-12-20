"""The optional second opinion and web lookup (X6). No test talks to the internet."""

import json
import time

import fakes
import pytest
import sample_images as s
from app.config import Settings, get_settings
from app.services import external, gemini, web
from app.services.gemini import Opinion, fill_in
from app.services.parsing import parse_fields
from app.services.web import WebError
from helpers import add_user, headers_for, sign_in
from PIL import Image
from test_pipeline_api import CLEAR, _reference_data, check  # noqa: F401 (a fixture)

KEY = "made-up-key-for-tests"
SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32, gemini_api_key=KEY)
SAYS = {
    "medicine_name": "Samplomol 500",
    "batch_number": "SMP2401A",
    "expiry_date": "02/2028",
    "visualVerdict": "SUSPICIOUS",
    "visualScore": 35,
    "visualIssues": ["The seal looks\nbroken"],
    "visualEvidence": ["Sharp print"],
}


def reply(content: dict | str, **candidate) -> dict:
    text = content if isinstance(content, str) else json.dumps(content)
    return {"candidates": [{"content": {"parts": [{"text": text}]}, **candidate}]}


@pytest.fixture
def online(monkeypatch):
    """Switches Gemini on and records every request. `answers` maps a part of the address."""
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    get_settings.cache_clear()
    calls, answers = [], {"generativelanguage": reply(SAYS)}

    def fetch(url, **options):
        calls.append((url, options))
        for part, answer in answers.items():
            if part in url:
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise WebError("answer 404")

    monkeypatch.setattr(gemini, "fetch_json", fetch)
    monkeypatch.setattr(external, "fetch_json", fetch)
    return calls, answers


@pytest.fixture
def offline(monkeypatch):
    def never(*_args, **_options):
        raise AssertionError("a request was sent")

    monkeypatch.setattr(web.urllib.request, "urlopen", never)


# --- Off unless there is a key ---------------------------------------------------------------


def test_gemini_is_off_by_default(client, monkeypatch, offline):
    assert Settings(_env_file=None, jwt_secret="x" * 32).gemini_api_key is None
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    headers = headers_for(client)
    body = check(client, headers)
    assert body["verification_status"] == "APPEARS_GENUINE"
    assert body["opinion"]["status"] == body["steps"]["opinion"] == "not_configured"
    assert body["models"]["Gemini"] == "not configured"
    url = f"/api/verifications/{body['verification_id']}/external"
    assert client.get(url, headers=headers).json()["status"] == "not_configured"
    assert client.get("/api/features").json()["gemini"] is False


def test_an_empty_key_is_no_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    assert get_settings().gemini_api_key is None


def test_the_key_can_be_in_config_txt(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / "config.txt").write_text(f"GEMINI_API_KEY={KEY}\n", encoding="utf-8")
    settings = Settings(_env_file=tmp_path / "config.txt", jwt_secret="x" * 32)
    assert settings.gemini_api_key.get_secret_value() == KEY
    assert KEY not in repr(settings)


# --- On ---------------------------------------------------------------------------------------


def test_the_opinion_is_shown_and_does_not_decide(client, monkeypatch, online):
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    body = check(client, headers_for(client))
    assert body["verification_status"] == "APPEARS_GENUINE"
    assert body["opinion"] == {
        "status": "done",
        "model": get_settings().gemini_model,
        "verdict": "SUSPICIOUS",
        "score": 35,
        "issues": ["The seal looks broken"],
        "evidence": ["Sharp print"],
    }
    assert body["visual"] == {"score": 35, "model": None, "gemini": 35, "gemini_weight": 0.5}


def test_only_the_photo_is_sent(client, monkeypatch, online):
    calls, _ = online
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    add_user(email="private.person@test.example")
    check(client, sign_in(client, "private.person@test.example"))
    ((url, options),) = calls
    assert KEY not in url
    assert options["headers"] == {"x-goog-api-key": KEY}
    assert options["timeout"] == get_settings().gemini_timeout_seconds
    sent = json.dumps(options["body"])
    assert "private.person" not in sent
    assert "Test User" not in sent
    assert set(options["body"]["contents"][0]["parts"][0]) == {"inline_data"}


def test_gemini_fills_in_what_is_missing_but_cannot_decide_alone(client, monkeypatch, online):
    body = check(client, headers_for(client))  # the app itself reads nothing
    assert body["ocr_batch_number"] == "SMP2401A"
    assert {field["source"] for field in body["fields"] if field["read"]} == {"ai"}
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert "read by Gemini only" in body["explanation"]


def test_a_difference_that_only_gemini_read_is_not_suspicious(client, monkeypatch, online):
    _, answers = online
    answers["generativelanguage"] = reply(SAYS | {"expiry_date": "02/2030"})
    fakes.package_says(monkeypatch, "Samplomol 500", "BATCH SMP2401A")
    body = check(client, headers_for(client))
    assert body["verification_status"] == "UNABLE_TO_VERIFY"
    assert any("2030" in issue for issue in body["issues"])


@pytest.mark.parametrize(
    "answer",
    [
        WebError("answer 500"),
        WebError("TimeoutError"),
        {"error": "quota"},
        {"candidates": []},
        reply("I cannot help with that."),
        reply([1, 2]),
        reply({"visualVerdict": "GENUINE", "visualScore": "many"}),
        RuntimeError("something unforeseen"),
    ],
)
def test_no_failure_of_gemini_stops_a_check(client, monkeypatch, online, answer):
    _, answers = online
    answers["generativelanguage"] = answer
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    body = check(client, headers_for(client))
    assert body["verification_status"] == "APPEARS_GENUINE"
    assert body["opinion"]["status"] == "failed"


def test_a_slow_answer_is_not_waited_for(monkeypatch):
    monkeypatch.setattr(gemini, "look", lambda *_args: time.sleep(1.5))
    started = time.monotonic()
    asked = gemini.start(Image.new("RGB", (9, 9)), SETTINGS)
    assert gemini.finish(asked, 0.1).status == "failed"
    assert time.monotonic() - started < 1


def test_strange_answers_are_cleaned(monkeypatch):
    strange = {
        "medicine_name": 12,
        "visualVerdict": "DEFINITELY_FAKE",
        "visualScore": 900,
        "visualIssues": ["x" * 5000, "", "a\x00b"] * 9,
        "visualEvidence": "not a list",
    }
    monkeypatch.setattr(gemini, "fetch_json", lambda *_a, **_o: reply(strange))
    found = gemini.look(Image.fromarray(s.package_photo(0, 400, 300)), SETTINGS)
    assert (found.verdict, found.score, found.evidence) == ("UNCERTAIN", 100, ())
    assert len(found.issues) <= 6
    assert max(map(len, found.issues)) <= 240
    assert found.fields == {}


# --- Filling in --------------------------------------------------------------------------------


def opinion(**fields) -> Opinion:
    return Opinion("done", fields=fields)


def test_clear_print_stays():
    text = parse_fields(fakes.lines(*fakes.GENUINE))
    after = fill_in(text, opinion(batch_number="ZZZ1", expiry_date="01/2031"), SETTINGS)
    assert after == text


def test_a_misspelled_brand_is_not_corrected():
    """Language models like to write the usual spelling, which would hide the sign of a fake."""
    text = parse_fields(fakes.lines("Samplomoll 500", "BATCH SMP2401A"))
    after = fill_in(text, opinion(medicine_name="Samplomol 500"), SETTINGS)
    assert after.medicine_name.value == "Samplomoll 500"


def test_the_name_is_corrected_when_the_app_took_the_wrong_line():
    text = parse_fields(fakes.lines("NEW FORMULA", "Samplomol 500"))
    assert text.medicine_name.value == "NEW FORMULA"
    after = fill_in(text, opinion(medicine_name="Samplomol 500"), SETTINGS)
    assert (after.medicine_name.value, after.medicine_name.source) == ("Samplomol 500", "ai")


def test_unclear_print_is_replaced_and_nonsense_is_not_taken():
    text = parse_fields(fakes.lines("BATCH SMP24", confidence=0.3))
    after = fill_in(text, opinion(batch_number="SMP2401A", expiry_date="soon"), SETTINGS)
    assert after.batch_number.value == "SMP2401A"
    assert after.expiry_date is None
    assert fill_in(text, opinion(batch_number="unknown"), SETTINGS) == text


# --- The web lookup -------------------------------------------------------------------------------

FOUND = {
    "active_ingredient": "paracetamol",
    "usual_use": "Pain and fever.",
    "is_real_product": "yes",
    "alerts": [],
}
PAGES = {
    "webSearchQueries": ["samplomol"],
    "groundingChunks": [
        {"web": {"uri": "https://regulator.example/a", "title": "Regulator"}},
        {"web": {"uri": "javascript:alert(1)", "title": "Bad"}},
    ],
}


def test_web_search_with_sources(online):
    calls, answers = online
    text = f"Here it is:\n```json\n{json.dumps(FOUND)}\n```"
    answers["generativelanguage"] = reply(text, groundingMetadata=PAGES)
    found = external.look_up("Samplomol 500", "500 mg", SETTINGS)
    assert (found["status"], found["active_ingredient"]) == ("done", "paracetamol")
    assert found["label"] == "External reference, not proof of authenticity"
    assert found["sources"] == [{"title": "Regulator", "url": "https://regulator.example/a"}]
    assert calls[0][1]["body"]["tools"] == [{"google_search": {}}]
    external.look_up("samplomol 500", "500 mg", SETTINGS)
    assert len(calls) == 1  # remembered


def test_public_sources_are_the_fallback(online):
    _, answers = online
    answers["generativelanguage"] = WebError("answer 429")
    answers["api.fda.gov"] = {
        "results": [
            {
                "openfda": {"substance_name": ["ACETAMINOPHEN"], "brand_name": ["Sample"]},
                "indications_and_usage": ["For pain."],
            }
        ]
    }
    answers["wikipedia.org"] = {
        "type": "standard",
        "title": "Paracetamol",
        "extract": "A medicine.",
        "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Paracetamol"}},
    }
    found = external.look_up("Paracetamol", None, SETTINGS)
    assert (found["status"], found["usual_use"]) == ("done", "For pain.")
    assert len(found["sources"]) == 2


@pytest.mark.parametrize(
    ("error", "status"), [("answer 404", "nothing_found"), ("URLError", "failed")]
)
def test_nothing_found_and_no_connection_are_different(online, error, status):
    _, answers = online
    for part in ("generativelanguage", "api.fda.gov", "wikipedia.org"):
        answers[part] = WebError(error)
    assert external.look_up("Samplomol", None, SETTINGS)["status"] == status


def test_only_the_medicine_is_looked_up(client, monkeypatch, online):
    calls, answers = online
    fakes.package_says(monkeypatch, *fakes.GENUINE)
    headers = headers_for(client)
    number = check(client, headers)["verification_id"]
    calls.clear()
    answers["generativelanguage"] = reply(FOUND, groundingMetadata=PAGES)
    found = client.get(f"/api/verifications/{number}/external", headers=headers).json()
    assert found["status"] == "done"
    sent = json.dumps(calls[0][1]["body"])
    assert "Samplomol 500" in sent
    for private in ("SMP2401A", "Test User", "test.example"):
        assert private not in sent


def test_web_errors_do_not_hold_the_address(monkeypatch):
    def broken(*_args, **_options):
        raise OSError("failed for https://private.example/?q=secret")

    monkeypatch.setattr(web.urllib.request, "urlopen", broken)
    with pytest.raises(WebError) as caught:
        web.fetch_json("https://private.example", params={"q": "secret"}, timeout=1)
    assert "secret" not in str(caught.value)
    with pytest.raises(WebError):
        web.fetch_json("http://private.example", timeout=1)
