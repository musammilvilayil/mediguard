"""Goes through the acceptance checklist on a second, empty copy in Docker, and then removes it.

Run from the repo root: npm run accept
It uses its own ports, database and photo storage, so your own data is not touched. It needs about
1 GB of free memory. Stop your own copy first (docker compose stop) if that is tight.
"""

import os
import re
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
SAMPLES = REPO / "frontend" / "public" / "samples"
PROJECT = "mediguard-acceptance"
WEB, API = "http://localhost:5273", "http://localhost:8110"
PORTS = {
    "FRONTEND_PORT": "5273",
    "BACKEND_PORT": "8110",
    "MYSQL_PORT": "3407",
    "FRONTEND_ORIGIN": WEB,
    "BIND_ADDRESS": "127.0.0.1",
    "APP_ENV": "development",
    "SEED_DEMO_DATA": "true",
}
TABLES = {
    "users",
    "medicines",
    "medicine_batches",
    "verifications",
    "verification_details",
    "flagged_reports",
}
results: list[bool] = []


def compose(*words: str, quiet: bool = True) -> str:
    done = subprocess.run(  # noqa: S603
        ["docker", "compose", "-p", PROJECT, *words],  # noqa: S607
        cwd=REPO,
        env={**os.environ, **PORTS},
        capture_output=quiet,
        text=True,
        encoding="utf-8",
    )
    if done.returncode:
        sys.exit(f"docker compose {words[0]} failed:\n{(done.stderr or '')[-1500:]}")
    return done.stdout or ""


def check(number: int, title: str, test: Callable[[], str]) -> None:
    try:
        said, passed = test(), True
    except (AssertionError, KeyError, requests.RequestException) as exc:
        said, passed = f"{type(exc).__name__}: {exc}", False
    results.append(passed)
    print(f"{'pass' if passed else 'FAIL'}  {number}. {title}\n      {said}", flush=True)


class Person:
    """Someone who is signed in."""

    def __init__(self, email: str, password: str):
        answer = requests.post(
            f"{API}/api/auth/login", json={"email": email, "password": password}, timeout=20
        )
        assert answer.status_code == 200, f"{email}: {answer.status_code} {answer.text}"
        self.role = answer.json()["user"]["role"]
        self.headers = {"Authorization": f"Bearer {answer.json()['access_token']}"}

    def ask(self, method: str, path: str, expect: int = 200, **more) -> requests.Response:
        answer = requests.request(
            method, f"{API}/api{path}", headers=self.headers, timeout=90, **more
        )
        assert answer.status_code == expect, f"{path}: {answer.status_code} {answer.text[:300]}"
        return answer

    def upload(self, photo: bytes | str, expect: int = 201) -> dict:
        data = (SAMPLES / f"{photo}.jpg").read_bytes() if isinstance(photo, str) else photo
        files = {"image": ("photo.jpg", data, "image/jpeg")}
        return self.ask("POST", "/verifications", expect, files=files).json()

    def history(self) -> dict:
        return self.ask("GET", "/verifications/history").json()


def demo_accounts() -> dict[str, tuple[str, str]]:
    """From the table in the README, so that the README is tested too."""
    text = (REPO / "README.md").read_text(encoding="utf-8")
    found = re.findall(r"\| `(\w+)@mediguard\.example` \| `([^`]+)` \|", text)
    return {name: (f"{name}@mediguard.example", password) for name, password in found}


def mysql(query: str) -> list[str]:
    command = f'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot -Ne "{query}"'
    return compose("exec", "-T", "mysql", "sh", "-c", command).split()


def main() -> None:
    if not dotenv_values(REPO / ".env").get("JWT_SECRET"):
        sys.exit("Run npm run setup first: .env is missing.")
    started = time.monotonic()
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
        assert len(roles) == 4, roles
        new = {"full_name": "New Person", "email": "new@test.example", "password": "a-new-password"}
        answer = requests.post(f"{API}/api/auth/register", json=new, timeout=20)
        assert answer.status_code == 201, answer.text
        people["new"] = Person(new["email"], new["password"])
        assert people["new"].role == "CONSUMER"
        refused = 0
        for name, person in people.items():
            for route in ("users", "reports", "stats", "medicines"):
                expect = 200 if name == "admin" else 403
                person.ask("GET", f"/admin/{route}", expect)
                refused += expect == 403
        return f"Signed in as {', '.join(sorted(roles))}. {refused} admin requests refused with 403"

    def readable() -> str:
        one = saved["good"] = people["new"].upload("matches-records")
        fields = {f["field"]: f for f in one["fields"]}
        assert len(fields) == 4
        assert all(fields[f]["read"] for f in fields), fields
        assert one["explanation"]
        assert one["disclaimer"]
        again = people["new"].history()
        assert [i["verification_id"] for i in again["items"]] == [one["verification_id"]]
        read = ", ".join(str(f["read"]) for f in one["fields"])
        return (
            f"{one['verification_status']}. Read: {read}. Saved as check {one['verification_id']}"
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
        return f"Blurry: {tips[0]} | Empty table: {tips[1]}"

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
        said = [w for w in one["warnings"] if "model" in w]
        assert said, one["warnings"]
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
        return f"{len(names)} tables, {keys[0]} foreign keys. npm run test:mysql checks the rules"

    print(
        f"Acceptance run, {datetime.now():%Y-%m-%d %H:%M}. Starting an empty copy ...", flush=True
    )
    compose("down", "--volumes", "--remove-orphans")
    try:
        compose("up", "--build", "--detach")
        check(1, "One command starts everything, with sample data", starts)
        check(2, "Four roles sign in, registering works, admin routes are closed", accounts)
        check(3, "A readable photo gives a complete result in the history", readable)
        check(4, "An unusable photo gives no verdict, and a tip", unusable)
        check(5, "Conflict, unknown batch and match give the right answers", rules)
        check(6, "Without a visual model the result says so", no_model)
        check(7, "A report is pending until an admin answers it", reporting)
        check(8, "A failure is never shown as a result", failure)
        check(9, "Exactly six tables, with foreign keys", tables)
    finally:
        compose("down", "--volumes", "--remove-orphans")
    print(f"{sum(results)} of {len(results)} passed in {time.monotonic() - started:.0f} s")
    sys.exit(0 if len(results) == 9 and all(results) else 1)


if __name__ == "__main__":
    main()
