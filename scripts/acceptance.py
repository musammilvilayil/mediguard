"""Goes through the acceptance checklist on a second, empty copy in Docker, and then removes it.

Run from the repo root: npm run accept
It uses its own ports, database and photo storage, so your own data is not touched. It needs about
1 GB of free memory. Stop your own copy first (docker compose stop) if that is tight.
The outcome is written to docs/ACCEPTANCE.md.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import datetime
from io import BytesIO
from pathlib import Path

import numpy as np
import requests
from dotenv import dotenv_values
from drawn_boxes import empty_table
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
SAMPLES = REPO / "datasets" / "medicine_images"
CODES = REPO / "datasets" / "qr_samples"
PAGE = REPO / "docs" / "ACCEPTANCE.md"
# Docker refuses files that OneDrive has synced ("invalid file request"), so it builds from here.
COPY = Path.home() / ".mediguard" / "acceptance-copy"
PROJECT = "mediguard-acceptance"
# Windows tries another address first for "localhost", which costs two seconds per request.
WEB, API = "http://localhost:5273", "http://127.0.0.1:8110"
PORTS = {
    "FRONTEND_PORT": "5273",
    "BACKEND_PORT": "8110",
    "MYSQL_PORT": "3407",
    "FRONTEND_ORIGIN": WEB,
    "BIND_ADDRESS": "127.0.0.1",
    "APP_ENV": "development",
    "SEED_DEMO_DATA": "true",
    # The checklist is about an installation without a key, whatever .env says.
    "GEMINI_API_KEY": "",
    "KEEP_OFFLINE": "true",
    "MAX_ANONYMOUS_CHECKS_PER_10_MINUTES": "",
}
TABLES = {
    "medicine_clinical_trials",
    "users",
    "manufacturers",
    "medicines",
    "medicine_batches",
    "verifications",
    "verification_details",
    "verification_findings",
    "flagged_reports",
    "audit_events",
    "data_sources",
    "data_sync_logs",
    "active_ingredients",
    "medicine_ingredients",
    "medicine_information",
    "medicine_interactions",
    "medicine_price_records",
    "price_comparison_history",
    "medicine_qr_codes",
    "qr_scan_history",
    "rare_disease_medicines",
    "medicine_country_status",
    "medicine_availability_records",
    "expert_review_requests",
    "expert_review_responses",
    "expert_review_activity",
    "notifications",
}
CHECKS = 28
results: list[tuple[int, str, bool, str]] = []


def compose(*words: str, quiet: bool = True) -> str:
    done = subprocess.run(  # noqa: S603
        ["docker", "compose", "--env-file", REPO / ".env", "-p", PROJECT, *words],  # noqa: S607
        cwd=COPY,
        env={**os.environ, **PORTS},
        capture_output=quiet,
        text=True,
        encoding="utf-8",
    )
    if done.returncode:
        sys.exit(f"docker compose {words[0]} failed:\n{(done.stderr or '')[-1500:]}")
    return done.stdout or ""


def copy_project() -> None:
    """Every file that belongs to the project, and the downloaded model weights."""
    shutil.rmtree(COPY, ignore_errors=True)
    names = run("git", "ls-files", "--cached", "--others", "--exclude-standard").split("\n")
    weights = (REPO / "model_weights").glob("*")
    files = {REPO / name for name in names if name} | set(weights)
    for file in files:
        if file.is_file():
            target = COPY / file.relative_to(REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)


def check(number: int, title: str, test: Callable[[], str]) -> None:
    try:
        said, passed = test(), True
    except (AssertionError, KeyError, requests.RequestException) as exc:
        said, passed = f"{type(exc).__name__}: {exc}", False
    results.append((number, title, passed, " ".join(said.split())))
    print(f"{'pass' if passed else 'FAIL'}  {number}. {title}\n      {said}", flush=True)


class Visitor:
    """Somebody without an account."""

    def __init__(self) -> None:
        self.headers: dict[str, str] = {}

    def ask(self, method: str, path: str, expect: int = 200, **more) -> requests.Response:
        answer = requests.request(
            method, f"{API}/api{path}", headers=self.headers, timeout=90, **more
        )
        assert answer.status_code == expect, f"{path}: {answer.status_code} {answer.text[:300]}"
        return answer

    def upload(
        self, photo: bytes | str, expect: int = 201, to: str = "/verifications", **typed: str
    ) -> dict:
        data = (SAMPLES / f"{photo}.jpg").read_bytes() if isinstance(photo, str) else photo
        files = {"image": ("photo.jpg", data, "image/jpeg")}
        return self.ask("POST", to, expect, files=files, data=typed).json()


class Person(Visitor):
    """Someone who is signed in."""

    def __init__(self, email: str, password: str) -> None:
        super().__init__()
        answer = self.ask("POST", "/auth/login", json={"email": email, "password": password})
        self.role = answer.json()["user"]["role"]
        self.number = answer.json()["user"]["user_id"]
        self.headers = {"Authorization": f"Bearer {answer.json()['access_token']}"}

    def history(self) -> dict:
        return self.ask("GET", "/verifications/history").json()


def demo_accounts() -> dict[str, tuple[str, str]]:
    """From the table in the README, so that the README is tested too."""
    text = (REPO / "README.md").read_text(encoding="utf-8")
    found = re.findall(r"\| `(\w+)@mediguard\.example` \| `([^`]+)` \|", text)
    return {name: (f"{name}@mediguard.example", password) for name, password in found}


def expected_answers() -> dict[str, str]:
    """From the table in datasets/medicine_images/README.md, so that this table is tested too."""
    text = (SAMPLES / "README.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| `([\w-]+)\.jpg` \|.*\| ([A-Za-z ]+) \|$", text, re.M)
    return {name: answer.upper().replace(" ", "_") for name, answer in rows}


def mysql(query: str) -> list[str]:
    command = f'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot -Ne "{query}"'
    return compose("exec", "-T", "mysql", "sh", "-c", command).split()


def stored() -> tuple[int, int]:
    """(checks in the database, photos on the disk)"""
    checks = int(mysql("SELECT COUNT(*) FROM mediguard_db.verifications")[0])
    files = compose("exec", "-T", "backend", "find", "/data/uploads", "-type", "f")
    return checks, len(files.split())


def run(*command: str, folder: Path = REPO) -> str:
    """Another program of this project. Its last lines are the error message if it fails."""
    done = subprocess.run(  # noqa: S603
        [shutil.which(command[0]) or command[0], *command[1:]],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    said = f"{done.stdout}\n{done.stderr}"
    assert done.returncode == 0, f"{' '.join(command)}: {said[-600:]}"
    return said


def write_page(started: datetime, seconds: float) -> None:
    commit = run("git", "rev-parse", "--short", "HEAD").strip()
    changed = [
        line[3:]
        for line in run("git", "status", "--porcelain").splitlines()
        if line.strip() and not line.endswith("docs/ACCEPTANCE.md")
    ]
    passed = sum(ok for _, _, ok, _ in results)
    rows = [
        f"| {number} | {title} | {'Pass' if ok else '**FAIL**'} | {said.replace('|', '/')} |"
        for number, title, ok, said in sorted(results)
    ]
    PAGE.write_text(
        "\n".join(
            [
                "# Acceptance checklist",
                "",
                f"**{passed} of {CHECKS} passed** on {started:%Y-%m-%d at %H:%M}, at commit "
                f"`{commit}`{' with later changes' if changed else ''}, in {seconds / 60:.0f} "
                "minutes.",
                "",
                "`npm run accept` wrote this page. It starts a second, empty copy of MediGuard in "
                "Docker, uses it the way the website does, and removes it again. Points 1 to 12 "
                "come from the first instructions, 13 to 23 from the addendum, 24 to 28 from the "
                "specification of the platform (PLATFORM_SPEC.md).",
                "",
                "| | What must work | Result | What was seen |",
                "|---|---|---|---|",
                *rows,
                "",
                "## Not covered here",
                "",
                "- **Real medicine packages.** All photos here are drawings of made-up products.",
                "- **The visual model.** It is left out of the app, so only the path without it is "
                "checked.",
                "- **Live answers from Gemini.** There is no key. The code was tested with "
                "recorded answers.",
                "- **A person who has never seen the project.** Point 12 checks that the commands, "
                "files and links in the README exist, not that the text is easy to follow.",
                "",
            ]
        ),
        encoding="utf-8",
        newline="\n",
    )


def main() -> None:
    if not dotenv_values(REPO / ".env").get("JWT_SECRET"):
        sys.exit("Run npm run setup first: .env is missing.")
    started = time.monotonic()
    began = datetime.now()
    visitor = Visitor()
    people: dict[str, Person] = {}
    saved: dict[str, dict] = {}

    def starts() -> str:
        for address in (WEB, f"{API}/docs", f"{API}/api/health"):
            for _ in range(60):
                try:
                    if requests.get(address, timeout=5).ok:
                        break
                except requests.RequestException:
                    time.sleep(1)
            else:
                raise AssertionError(f"{address} does not answer")
        seeded = mysql("SELECT COUNT(*) FROM mediguard_db.medicine_batches")[0]
        assert int(seeded) > 0
        seconds = time.monotonic() - started
        return f"Website, /docs and database answer after {seconds:.0f} s, {seeded} sample batches"

    def accounts() -> str:
        for name, account in demo_accounts().items():
            people[name] = Person(*account)
        roles = {person.role for person in people.values()}
        assert roles == {"CONSUMER", "HEALTHCARE_PROFESSIONAL", "ADMIN"}, roles
        nobody = {"full_name": "No One", "email": "no@test.example", "password": "a-new-password"}
        visitor.ask("POST", "/auth/register", 422, json={**nobody, "role": "PHARMACIST"})
        new = {"full_name": "New Person", "email": "new@test.example", "password": "a-new-password"}
        visitor.ask("POST", "/auth/register", 201, json=new)
        people["new"] = Person(new["email"], new["password"])
        assert people["new"].role == "CONSUMER"
        refused = 0
        for name, person in people.items():
            for route in ("users", "reports", "stats", "medicines", "manufacturers"):
                expect = 200 if name == "admin" else 403
                person.ask("GET", f"/admin/{route}", expect)
                refused += expect == 403
        return f"Signed in as {', '.join(sorted(roles))}. {refused} admin requests refused with 403"

    def readable() -> str:
        one = saved["good"] = people["new"].upload("matches-records")
        fields = {f["field"]: f for f in one["fields"]}
        assert len(fields) == 4
        assert all(fields[f]["read"] for f in fields), fields
        for part in ("explanation", "recommendation", "disclaimer", "evidence", "record", "models"):
            assert one[part], part
        assert 0 <= one["confidence"] <= 100
        again = people["new"].history()
        assert [i["verification_id"] for i in again["items"]] == [one["verification_id"]]
        read = ", ".join(str(f["read"]) for f in one["fields"])
        return (
            f"{one['verification_status']}, evidence {one['confidence']} of 100. Read: {read}. "
            f"Saved as check {one['verification_id']}"
        )

    def unusable() -> str:
        blurry = people["new"].upload("blurry")
        data = BytesIO()
        Image.fromarray(empty_table(np.random.default_rng(1))).save(data, "JPEG", quality=90)
        nothing = people["new"].upload(data.getvalue())
        tips = []
        for one in (blurry, nothing):
            assert one["verification_status"] == "UNABLE_TO_VERIFY", one["verification_status"]
            tips.append(" ".join(i["tip"] for i in one["quality"]["issues"]) or one["explanation"])
        assert blurry["quality"]["issues"]
        return f"Blurry: {tips[0]} Empty table: {tips[1]}"

    def rules() -> str:
        wrong = saved["wrong"] = people["new"].upload("wrong-expiry-date")
        unknown = people["new"].upload("unknown-batch")
        found = [c["verification_status"] for c in (wrong, unknown, saved["good"])]
        assert found == ["SUSPICIOUS", "UNABLE_TO_VERIFY", "APPEARS_GENUINE"], found
        return f"Wrong date: {found[0]}. Unknown batch: {found[1]}. Matching record: {found[2]}"

    def no_model() -> str:
        one = saved["good"]
        assert one["cnn_available"] is False, "a trained model is installed"
        assert one["cnn_score"] is None
        said = [w for w in (*one["warnings"], *one["models"].values()) if "model" in w.lower()]
        assert said, (one["warnings"], one["models"])
        return said[0]

    def reporting() -> str:
        check_id = saved["wrong"]["verification_id"]
        body = {"verification_id": check_id, "report_reason": "The date looks printed over"}
        report = people["new"].ask("POST", "/reports", 201, json=body).json()
        assert report["review_status"] == "PENDING"
        answer = {"review_status": "RESOLVED", "admin_remarks": "Passed on to the pharmacy"}
        path = f"/admin/reports/{report['report_id']}"
        people["new"].ask("PATCH", path, 403, json=answer)
        people["admin"].ask("PATCH", path, json=answer)
        row = people["admin"].ask("GET", "/admin/reports").json()["items"][0]
        assert row["review_status"] == "RESOLVED"
        assert row["admin_remarks"] == answer["admin_remarks"]
        assert row["reviewer_name"]
        assert row["reviewed_at"]
        after = people["new"].ask("GET", f"/verifications/{check_id}").json()
        assert after["verification_status"] == "SUSPICIOUS"
        return f"PENDING, then RESOLVED by {row['reviewer_name']} at {row['reviewed_at'][:16]}"

    def failure() -> str:
        before = people["new"].history()["total"]
        compose("stop", "mysql")
        answer = people["new"].upload("matches-records", expect=503)
        assert answer["retryable"] is True, answer
        assert "verification_status" not in answer
        compose("start", "mysql")
        for _ in range(60):
            try:
                total = people["new"].history()["total"]
                break
            except (AssertionError, requests.RequestException):
                time.sleep(1)
        assert total == before, (before, total)
        after = people["new"].upload("matches-records")["verification_status"]
        return f"Database stopped: “{answer['detail']}” Nothing saved. Afterwards: {after}"

    def tables() -> str:
        names = mysql("SHOW TABLES FROM mediguard_db")
        assert set(names) == TABLES, names
        keys = mysql(
            "SELECT COUNT(*) FROM information_schema.referential_constraints "
            "WHERE constraint_schema = 'mediguard_db'"
        )
        rules = mysql(
            "SELECT COUNT(*) FROM information_schema.check_constraints "
            "WHERE constraint_schema = 'mediguard_db'"
        )
        return (
            f"{len(names)} tables, {keys[0]} foreign keys, {rules[0]} rules on values. "
            "npm run test:mysql tries to break them"
        )

    # --- From the addendum ---

    def without_account() -> str:
        one = saved["anonymous"] = visitor.upload("matches-records")
        path = f"/verifications/{one['verification_id']}"
        assert one["verification_status"] == "APPEARS_GENUINE", one["verification_status"]
        assert one["actor_role"] == "CONSUMER"
        for closed in (path, f"{path}/image"):
            visitor.ask("GET", closed, 404)
            people["new"].ask("GET", closed, 404)
        visitor.ask("GET", "/verifications/history", 401)
        with_pass = Visitor()
        with_pass.headers = {"X-Check-Pass": one["access_pass"]}
        assert with_pass.ask("GET", path).json()["verification_id"] == one["verification_id"]
        assert with_pass.ask("GET", f"{path}/image").content[:2] == b"\xff\xd8"
        with_pass.ask("GET", f"/verifications/{saved['good']['verification_id']}", 404)
        people["pass"] = with_pass
        return (
            "Checked and opened again with the pass. Closed without it, and it opens nothing else"
        )

    def review_request() -> str:
        number = saved["anonymous"]["verification_id"]
        body = {"verification_id": number, "report_reason": "Please look at the seal"}
        visitor.ask("POST", "/reports", 404, json=body)
        report = people["pass"].ask("POST", "/reports", 201, json=body).json()
        assert report["review_status"] == "PENDING"
        people["pass"].ask("POST", "/reports", 409, json=body)
        waiting = people["admin"].ask("GET", "/admin/reports?review_status=PENDING").json()["items"]
        row = next(r for r in waiting if r["report_id"] == report["report_id"])
        assert (row["reporter_role"], row["reporter_name"]) == ("CONSUMER", None), row
        return "PENDING, sent by a CONSUMER without a name. A second one was refused"

    def nothing_saved() -> str:
        before = stored()
        found = people["new"].upload("matches-records", 200, "/verifications/preview")
        assert all(found["fields"][name] for name in ("medicine_name", "batch_number")), found
        assert stored() == before, (before, stored())
        filled = [name for name, field in found["fields"].items() if field]
        return (
            f"{len(filled)} of 6 details read, quality {found['quality']['score']} of 100. "
            f"Still {before[0]} checks and {before[1]} photos"
        )

    def corrections() -> str:
        recorded = saved["wrong"]["record"]["expiry_date"]
        shown = datetime.fromisoformat(recorded).strftime("%m/%Y")
        one = people["new"].upload("wrong-expiry-date", expiry_date=shown)
        assert list(one["fields_edited_by_user"]) == ["expiry_date"], one["fields_edited_by_user"]
        assert one["verification_status"] == "UNABLE_TO_VERIFY", one["verification_status"]
        same = people["new"].upload("matches-records", batch_number="")
        assert "batch_number" in same["fields_edited_by_user"]
        assert same["verification_status"] == "UNABLE_TO_VERIFY", same["verification_status"]
        read = one["fields_edited_by_user"]["expiry_date"]
        return (
            f"“{read}” on the box was typed over with the recorded {shown}: marked as changed, and "
            "the answer is UNABLE_TO_VERIFY, not genuine"
        )

    def all_samples() -> str:
        wanted, scores = expected_answers(), {}
        assert set(wanted) == {path.stem for path in SAMPLES.glob("*.jpg")}, wanted
        for name, answer in wanted.items():
            one = saved[name] = people["consumer"].upload(name)
            assert one["verification_status"] == answer, (name, one["verification_status"])
            scores[name] = one["quality"]["score"]
        assert scores["blurry"] < scores["matches-records"], scores
        assert saved["expired"]["expired"] is True
        assert any("misspelling" in issue for issue in saved["misspelled-brand"]["issues"])
        return (
            f"All {len(wanted)} answers as in the README of the photos. Photo score: blurry "
            f"{scores['blurry']}, clear {scores['matches-records']}"
        )

    def qr_codes() -> str:
        one = saved["other-batch-in-qr"]
        printed = next(f["read"] for f in one["fields"] if f["field"] == "batch_number")
        assert one["qr"]["batch"], one["qr"]
        assert one["qr"]["batch"] != printed
        assert one["verification_status"] == "SUSPICIOUS", one["verification_status"]
        issue = next(i for i in one["issues"] if "QR" in i)
        assert (
            any("QR" in item for item in saved["good"]["evidence"]) == saved["good"]["qr"]["found"]
        )
        return issue

    def no_gemini() -> str:
        assert visitor.ask("GET", "/features").json()["gemini"] is False
        one = saved["good"]
        assert one["opinion"]["status"] == "not_configured", one["opinion"]
        path = f"/verifications/{one['verification_id']}/external"
        answer = people["new"].ask("GET", path).json()
        assert answer["status"] == "not_configured", answer
        return f"Not configured, and checks work. The web lookup is labelled “{answer['label']}”"

    def staff() -> str:
        admin = people["admin"]
        account = {"email": "staff@test.example", "password": "first-password-1"}
        body = {**account, "full_name": "New Physician", "role": "HEALTHCARE_PROFESSIONAL"}
        people["clinician"].ask("POST", "/admin/users", 403, json=body)
        number = admin.ask("POST", "/admin/users", 201, json=body).json()["user_id"]
        person = Person(**account)
        assert person.role == "HEALTHCARE_PROFESSIONAL"
        admin.ask("PATCH", f"/admin/users/{number}", json={"is_active": False})
        person.ask("GET", "/auth/me", 401)
        refused = requests.post(f"{API}/api/auth/login", json=account, timeout=20).status_code
        assert refused in (401, 403), refused
        admin.ask("PATCH", f"/admin/users/{number}", json={"is_active": True})
        Person(**account)
        return "Added, signed in, switched off (stopped at once, no new sign-in), switched on again"

    def notes() -> str:
        path = f"/verifications/{saved['wrong']['verification_id']}"
        body = {"professional_notes": "Compared with the leaflet"}
        for name in ("new", "clinician"):
            people[name].ask("PATCH", f"{path}/notes", 403, json=body)
        seen = people["admin"].ask("PATCH", f"{path}/notes", json=body).json()
        assert seen["professional_notes"] == body["professional_notes"]
        own = people["new"].ask("GET", path).json()
        assert own.get("professional_notes") is None
        assert own.get("notes_by") is None
        assert own["verification_status"] == "SUSPICIOUS"
        people["clinician"].ask("GET", path, 404)
        return "Written and read by an admin only. A professional without the case sees nothing"

    def records() -> str:
        admin = people["admin"]
        maker = {"name": "SAMPLE Acceptance Pharma", "country": "India"}
        maker_id = admin.ask("POST", "/admin/manufacturers", 201, json=maker).json()[
            "manufacturer_id"
        ]
        medicine = {"medicine_name": "Acceptol", "manufacturer": maker["name"], "strength": "5 mg"}
        added = admin.ask("POST", "/admin/medicines", 201, json=medicine).json()
        assert added["manufacturer_id"] == maker_id
        path = f"/admin/medicines/{added['medicine_id']}"
        batch = {"batch_number": "ACC-1", "expiry_date": "2030-01-31"}
        batch_id = admin.ask("POST", f"{path}/batches", 201, json=batch).json()["batch_id"]
        for used in (f"/admin/manufacturers/{maker_id}", path):
            admin.ask("DELETE", used, 409)
        for unused in (
            f"/admin/batches/{batch_id}",
            path,
            f"/admin/manufacturers/{maker_id}",
        ):
            admin.ask("DELETE", unused, 204)
        return "Manufacturer, medicine and batch added. In use: not deletable. Afterwards: deleted"

    def activity() -> str:
        people["admin"].ask("GET", "/verifications/export?scope=all")
        for name in ("consumer", "reviewer", "clinician"):
            people[name].ask("GET", "/activity", 403)
        kinds = (
            *("signed_in", "user_created", "user_disabled", "manufacturer_added", "batch_added"),
            *("report_reviewed", "notes_changed", "history_exported"),
        )
        found = {}
        for kind in kinds:
            path = f"/activity?event_type={kind}"
            found[kind] = people["admin"].ask("GET", path).json()["total"]
        assert all(found.values()), found
        everything = json.dumps(people["admin"].ask("GET", "/activity?limit=100").json())
        assert "password-1" not in everything
        assert "leaflet" not in everything
        return ", ".join(f"{kind} {count}" for kind, count in found.items())

    def records_and_log() -> str:
        return f"{records()}. Log: {activity()}"

    def visitor_limit() -> str:
        """Last, because it uses up what visitors without an account may do."""
        used = 2  # by without_account and expert_review
        while used < 50:
            answer = requests.post(
                f"{API}/api/verifications",
                files={"image": ("p.jpg", (SAMPLES / "blurry.jpg").read_bytes(), "image/jpeg")},
                timeout=90,
            )
            if answer.status_code == 429:
                break
            assert answer.status_code == 201, answer.text[:300]
            used += 1
        assert used == 15, used
        assert answer.json()["retryable"] is True
        assert int(answer.headers["Retry-After"]) > 0
        people["new"].upload("matches-records")
        return f"{used} checks, then: “{answer.json()['detail']}” Signed-in people are not affected"

    # --- From the specification of the platform ---

    def expert_review() -> str:
        one = visitor.upload("wrong-expiry-date")
        assert one["verification_status"] == "SUSPICIOUS", one["verification_status"]
        body = {"verification_id": one["verification_id"], "consumer_message": "The date looks odd"}
        visitor.ask("POST", "/expert-reviews", 401, json=body)
        person = {"full_name": "Asks", "email": "asks@test.example", "password": "ask-password-1"}
        visitor.ask("POST", "/auth/register", 201, json=person)
        asks = Person(person["email"], person["password"])
        asks.headers["X-Check-Pass"] = one["access_pass"]
        review = asks.ask("POST", "/expert-reviews", 201, json=body).json()
        path = f"/expert-reviews/{review['review_number']}"
        for name in ("clinician", "reviewer", "new"):
            people[name].ask("GET", path, 404)
        doctor = people["clinician"]
        chosen = {"professional_id": doctor.number}
        doctor.ask("POST", f"/admin{path}/assign", 403, json=chosen)
        people["admin"].ask("POST", f"/admin{path}/assign", json=chosen)
        people["reviewer"].ask("GET", path, 404)
        case = doctor.ask("GET", path).json()
        doctor.ask("POST", f"{path}/start")
        answer = {
            "package_observations": "The last digits sit higher",
            "professional_assessment": "The date was probably changed",
        }
        doctor.ask("PUT", f"{path}/draft", json=answer)
        assert not asks.ask("GET", path).json().get("response")
        doctor.ask("POST", f"{path}/send", json=answer)
        seen = asks.ask("GET", path).json()
        assert seen["status"] == "RESPONSE_SENT", seen["status"]
        assert seen["response"]["professional_assessment"] == answer["professional_assessment"]
        assert doctor.ask("GET", path).json()["ai_report"] == case["ai_report"]
        told = asks.ask("GET", "/notifications").json()["total"]
        asks.ask("POST", f"{path}/close", json={})
        return (
            f"{review['review_number']}: guest, new account, assigned, draft, answer, closed. "
            f"{told} notifications. Others got 404, and the AI report stayed the same"
        )

    def scanner() -> str:
        found = {}
        for photo in sorted(CODES.glob("*.png")):
            files = {"image": (photo.name, photo.read_bytes(), "image/png")}
            one = visitor.ask("POST", "/qr/scans/image", 201, files=files).json()
            assert "does not prove" in one["note"]
            found[photo.stem] = one["scan_status"]
        assert found == {
            "registered-batch": "VERIFIED_INFORMATION",
            "registered-package": "VERIFIED_INFORMATION",
            "other-expiry-date": "INFORMATION_MISMATCH",
            "unknown-batch": "UNREGISTERED_CODE",
            "no-medicine": "UNABLE_TO_VERIFY",
        }, found
        return ", ".join(f"{name}: {status}" for name, status in found.items())

    def search() -> str:
        found = visitor.ask("GET", "/medicines?q=metfor").json()
        assert found["total"] > 1, found
        one = visitor.ask("GET", f"/medicines/{found['items'][0]['medicine_id']}").json()
        assert one["information"], "no medical information"
        assert one["source"]["name"], one["source"]
        assert visitor.ask("GET", "/medicines/suggestions?q=para").json()
        return f"“metfor” finds {found['total']} medicines. Source: {one['source']['name']}"

    def rare() -> str:
        everything = visitor.ask("GET", "/rare-medicines").json()["total"]
        indian = visitor.ask("GET", "/rare-medicines?country=IN&status=APPROVED_IN_COUNTRY").json()
        assert 0 < indian["total"] < everything, (indian["total"], everything)
        assert visitor.ask("GET", "/rare-medicines?q=gaucher").json()["total"] == 0
        assert visitor.ask("GET", "/rare-medicines?q=imiglucerase").json()["total"] == 1
        return f"{everything} medicines, {indian['total']} approved in India. Diseases find nothing"

    def prices() -> str:
        number = saved["anonymous"]["verification_id"]
        visitor.ask("GET", f"/verifications/{number}/prices", 404)
        found = people["pass"].ask("GET", f"/verifications/{number}/prices").json()
        assert 2 <= len(found["products"]) <= 10, len(found["products"])
        assert sum(one["is_scanned"] for one in found["products"]) == 1
        assert found["ceiling"]["amount"], found["ceiling"]
        for one in found["products"]:
            assert one["price"] is None or one["price"]["source"]["name"], one
        return (
            f"{len(found['products'])} products of the same formulation, "
            f"{found['lowest_unit_price']} to {found['highest_unit_price']} rupees for one tablet"
        )

    # --- Without the containers ---

    def automatic_tests() -> str:
        said = run("npm", "test")
        tests = re.findall(r"^.*\d+ passed.*$", said, re.M)
        assert tests, said[-300:]
        run("npm", "run", "lint")
        built = re.search(r"built in [\d.]+ ?m?s", run("npm", "run", "build"))
        return f"{tests[-1].strip(' =')}. Lint found nothing. Website {built.group()}"

    def measured_only() -> str:
        before = (REPO / "docs" / "EVALUATION.md").read_text(encoding="utf-8")
        run("npm", "run", "evaluate", "--", "report")
        after = (REPO / "docs" / "EVALUATION.md").read_text(encoding="utf-8")
        assert before == after, "docs/EVALUATION.md differs from the saved results"
        files = sorted(path.stem for path in (REPO / "docs" / "results").glob("*.json"))
        missing = len(re.findall(r"\*\*Not trained", after))
        trained = (
            f"“Not trained” stands in {missing} places" if missing else "All models are measured"
        )
        return (
            f"The page is exactly what the script makes from the saved results: {', '.join(files)}."
            f" {trained}"
        )

    def readme() -> str:
        text = (REPO / "README.md").read_text(encoding="utf-8")
        known = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
        named = set(re.findall(r"npm run ([\w:-]+)", text))
        assert named <= set(known), named - set(known)
        links = {link.split("#")[0] for link in re.findall(r"\]\((?!http)([^)]+)\)", text)} - {""}
        gone = [link for link in links if not (REPO / link).exists()]
        assert not gone, gone
        assert "START-MEDIGUARD.bat" in text
        assert (REPO / "START-MEDIGUARD.bat").exists()
        return f"{len(named)} commands and {len(links)} linked files exist, and its accounts work"

    print(f"Acceptance run, {began:%Y-%m-%d %H:%M}. Starting an empty copy ...", flush=True)
    copy_project()
    compose("down", "--volumes", "--remove-orphans")
    try:
        compose("up", "--build", "--detach")
        check(1, "One command starts everything, with sample data", starts)
        check(2, "Three roles sign in, registering works, admin routes are closed", accounts)
        check(3, "A readable photo gives a complete result in the history", readable)
        check(4, "An unusable photo gives no verdict, and a tip", unusable)
        check(5, "Conflict, unknown batch and match give the right answers", rules)
        check(6, "Without a visual model the result says so", no_model)
        check(7, "A report is pending until an admin answers it", reporting)
        check(8, "A failure is never shown as a result", failure)
        check(9, f"Exactly {len(TABLES)} tables, with foreign keys", tables)
        check(13, "Anybody can check a package without an account", without_account)
        check(14, "A visitor without an account can request a review", review_request)
        check(15, "Reading a photo for the form saves nothing", nothing_saved)
        check(16, "Corrected details are marked and cannot make a box genuine", corrections)
        check(17, "Every sample photo gets the promised answer", all_samples)
        check(18, "A QR code that names another batch makes a package suspicious", qr_codes)
        check(19, "Without a Gemini key everything works and says so", no_gemini)
        check(20, "An admin adds staff and switches accounts off", staff)
        check(21, "Internal notes are for admins only", notes)
        check(22, "Admins edit records, and the activity log shows it", records_and_log)
        check(24, "An expert review, from a guest to the answer", expert_review)
        check(25, "The QR scanner tells the four answers apart", scanner)
        check(26, "Anybody can search medicines, with their sources", search)
        check(27, "Rare disease medicines are found by name, not by disease", rare)
        check(28, "Prices of the same formulation, after a verification", prices)
        check(23, "Visitors without an account are limited", visitor_limit)
    finally:
        compose("down", "--volumes", "--remove-orphans")
        shutil.rmtree(COPY, ignore_errors=True)
    check(10, "All tests pass and the website builds", automatic_tests)
    check(11, "The evaluation page holds measured numbers only", measured_only)
    check(12, "The README is enough to run it", readme)
    seconds = time.monotonic() - started
    write_page(began, seconds)
    passed = sum(ok for _, _, ok, _ in results)
    print(f"{passed} of {CHECKS} passed in {seconds:.0f} s. See docs/ACCEPTANCE.md")
    sys.exit(0 if passed == len(results) == CHECKS else 1)


if __name__ == "__main__":
    main()
