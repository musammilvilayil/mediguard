"""Runs every photo in datasets/medicine_images and its folder real through the app and
compares the answers with the tables in their README files.

Run from the repo root: npm run check:samples
Only one folder: npm run check:samples -- datasets/medicine_images/real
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
from app.database.seed import seed_photo_tests, seed_reference_data  # noqa: E402
from app.models import Base  # noqa: E402
from app.services import verification  # noqa: E402
from app.services.uploads import prepare_upload  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

# The answer is the last cell, which tells this table from the one with the authors.
ROW = re.compile(r"^\| `(?P<file>[\w-]+\.jpg)` \|.*\| \**(?P<answer>[A-Za-z ]+)\** \|$", re.M)


def main() -> int:
    settings = Settings(_env_file=None, jwt_secret="x" * 32)
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    expected, wrong = {}, set()
    images = "datasets/medicine_images"
    for folder in (ROOT / name for name in sys.argv[1:] or (images, f"{images}/real")):
        table = dict(ROW.findall((folder / "README.md").read_text(encoding="utf-8")))
        wrong |= set(table) ^ {path.name for path in folder.glob("*.jpg")}
        expected |= {folder / file: answer for file, answer in table.items()}
    with Session(engine) as db:
        seed_reference_data(db)
        seed_photo_tests(db)
        for file, answer in expected.items():
            image = prepare_upload(file.read_bytes(), settings)
            evidence, _ = verification.gather_evidence(image, settings, {})
            outcome = verification.assess(db, evidence, settings, {})
            given = outcome.decision.status.replace("_", " ").capitalize()
            if given != answer:
                wrong.add(file.name)
            print(f"{file.name}: {given}, evidence {outcome.confidence} of 100", flush=True)
            if evidence.text and file.parent.name == "real":
                read = [
                    f"{name} {field.raw}{'' if field.labelled else ' (a guess)'}"
                    for name in (
                        "medicine_name",
                        "batch_number",
                        "manufacturing_date",
                        "expiry_date",
                    )
                    if (field := getattr(evidence.text, name))
                ]
                print(f"  read: {', '.join(read)}")
            for found in outcome.findings:
                if found.kind == "ISSUE":
                    print(f"  - {found.description}")
    print(f"Not as described: {', '.join(sorted(wrong))}" if wrong else "All as described.")
    return int(bool(wrong))


if __name__ == "__main__":
    sys.exit(main())
