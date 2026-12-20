"""Runs every photo in samples/ through the app and compares the answers with samples/README.md.

Run from the repo root: npm run check:samples
It uses the real models and a temporary database, and it saves nothing.
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("YOLO_OFFLINE", "true")

from app.config import Settings  # noqa: E402
from app.database.models import Base  # noqa: E402
from app.database.seed import seed_reference_data  # noqa: E402
from app.services import verification  # noqa: E402
from app.services.uploads import prepare_upload  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

ROW = re.compile(r"^\| `(?P<file>[\w-]+\.jpg)` \|.*\| \**(?P<answer>[A-Za-z ]+)\** \|", re.M)


def main() -> int:
    settings = Settings(_env_file=None, jwt_secret="x" * 32)
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    expected = dict(ROW.findall((ROOT / "samples" / "README.md").read_text(encoding="utf-8")))
    wrong = set(expected) ^ {path.name for path in (ROOT / "samples").glob("*.jpg")}
    with Session(engine) as db:
        seed_reference_data(db)
        for file, answer in expected.items():
            image = prepare_upload((ROOT / "samples" / file).read_bytes(), settings)
            evidence, _ = verification.gather_evidence(image, settings, {})
            outcome = verification.assess(db, evidence, settings, {})
            given = outcome.decision.status.replace("_", " ").capitalize()
            if given != answer:
                wrong.add(file)
            print(f"{file}: {given}, evidence {outcome.confidence} of 100")
            for found in outcome.findings:
                if found.kind == "ISSUE":
                    print(f"  - {found.description}")
    print(f"Not as described: {', '.join(sorted(wrong))}" if wrong else "All as described.")
    return int(bool(wrong))


if __name__ == "__main__":
    sys.exit(main())
