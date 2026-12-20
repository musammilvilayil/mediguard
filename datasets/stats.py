"""Counts what is in the raw sources and the prepared sets.

Run from the repo root: python datasets/stats.py [--write]
With --write, the tables in datasets/DATASETS.md are replaced by the ones printed here.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from sources import PROCESSED_DIR, SOURCES

DOCUMENT = Path(__file__).with_name("DATASETS.md")
START, END = "<!-- stats:start -->", "<!-- stats:end -->"
USES = {
    "package": "Finding the package",
    "label": "Finding the name, batch number and dates",
    "authenticity": "Comparing the look",
    "ocr": "Measuring text reading",
}


def table(header: list[str], rows: list[list]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def sources_table(sources=SOURCES) -> str:
    rows = []
    for item in sources:
        card = item.folder / "source.json"
        found = json.loads(card.read_text(encoding="utf-8")) if card.is_file() else {}
        license_name = found.get("license") or item.stated_license or "not stated"
        rows.append(
            [
                f"[{item.slug}]({item.url})",
                USES[item.use],
                license_name if found or license_name == "not stated" else f"{license_name} (plan)",
                f"{found['images']:,}"
                if found
                else f"{item.stated_images:,} (plan)"
                if item.stated_images
                else "unknown",
                ", ".join(found.get("classes") or []) or "",
                found.get("downloaded") or "not downloaded",
            ]
        )
    return table(["Source", "Used for", "License", "Images", "Classes", "Downloaded"], rows)


def set_tables(processed: Path = PROCESSED_DIR) -> str:
    parts = []
    for use in ("package", "label", "authenticity"):
        manifest = processed / use / "manifest.csv"
        if not manifest.is_file():
            parts.append(f"**{USES[use]}:** not prepared.")
            continue
        with manifest.open(encoding="utf-8") as file:
            photos = list(csv.DictReader(file))
        counts = Counter((p["source"], p["label"], p["split"]) for p in photos)
        rows = [
            [
                source,
                label or "",
                *(counts[source, label, split] for split in ("train", "val", "test")),
            ]
            for source, label in sorted({(p["source"], p["label"]) for p in photos})
        ]
        totals = Counter(p["split"] for p in photos)
        rows.append(["**Total**", "", totals["train"], totals["val"], totals["test"]])
        parts.append(
            f"**{USES[use]}:** {len(photos):,} photos\n\n"
            + table(["Source", "Class", "Train", "Validation", "Test"], rows)
        )
        synthetic = processed / use / "synthetic.csv"
        if synthetic.is_file():
            with synthetic.open(encoding="utf-8") as file:
                parts.append(
                    f"Synthetic photos, training only: {sum(1 for _ in csv.DictReader(file)):,}"
                )
    return "\n\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true", help="update datasets/DATASETS.md")
    text = f"### Sources\n\n{sources_table()}\n\n### Prepared sets\n\n{set_tables()}"
    if parser.parse_args().write:
        before, _, rest = DOCUMENT.read_text(encoding="utf-8").partition(START)
        after = rest.partition(END)[2]
        DOCUMENT.write_text(
            f"{before}{START}\n{text}\n{END}{after}", encoding="utf-8", newline="\n"
        )
        print(f"Updated {DOCUMENT.name}.")
    else:
        print(text)


if __name__ == "__main__":
    main()
