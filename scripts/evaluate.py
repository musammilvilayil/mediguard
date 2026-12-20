"""Measures MediGuard and writes docs/EVALUATION.md. Every number there comes from here.

Run from the repo root:
    npm run evaluate -- names       finding the medicine name on real product photos
    npm run evaluate -- text        reading drawn boxes
    npm run evaluate -- size        how small a photo can be
    npm run evaluate -- blur        how blurry a photo can be
    npm run evaluate -- decisions   whole checks of drawn boxes against known records
    npm run evaluate -- speed       time and memory
    npm run evaluate -- own FOLDER  your own photos, described in datasets/own_ocr_test/labels.csv
    npm run evaluate -- report      writes docs/EVALUATION.md from the saved results

Each measurement is saved in docs/results and only replaces its own earlier result.
"""

import argparse
import csv
import json
import os
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
from io import BytesIO
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / path) for path in ("backend", "datasets", "scripts")]
os.environ.setdefault("YOLO_OFFLINE", "true")

import cv2  # noqa: E402
import drawn_boxes  # noqa: E402
import numpy as np  # noqa: E402
import sources  # noqa: E402
from app.config import Settings  # noqa: E402
from app.database.models import Base, Manufacturer, Medicine, MedicineBatch  # noqa: E402
from app.services import matching, ocr, verification  # noqa: E402
from app.services.quality import assess_quality  # noqa: E402
from app.services.uploads import prepare_upload  # noqa: E402
from PIL import Image, UnidentifiedImageError  # noqa: E402
from rapidfuzz import fuzz  # noqa: E402
from rapidfuzz.distance import Levenshtein  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from training.common import run_details, save_json  # noqa: E402

RESULTS = ROOT / "docs" / "results"
SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)
WORKERS = 2  # each one loads the models, and the text reader itself uses several cores


def rate(hits: int, total: int) -> dict:
    """A share with its 95% Wilson interval, which shows how little a small sample proves."""
    if not total:
        return {"hits": 0, "of": 0, "share": None, "low": None, "high": None}
    z, p = 1.96, hits / total
    middle = p + z * z / (2 * total)
    spread = z * ((p * (1 - p) + z * z / (4 * total)) / total) ** 0.5
    low, high = ((middle + sign * spread) / (1 + z * z / total) for sign in (-1, 1))
    return {
        "hits": hits,
        "of": total,
        "share": round(p, 4),
        "low": round(max(0, low), 4),
        "high": round(min(1, high), 4),
    }


def spread_out(function, jobs: list) -> list:
    with ProcessPoolExecutor(WORKERS) as pool:
        return list(pool.map(function, jobs, chunksize=2))


# --- Names on real photos -------------------------------------------------------------


def brand_of(listing: str) -> str:
    """The shop writes "BUSCOPAN*6SUPP 10MG". The brand is what stands before the star.

    Without a star it is the first word. Shop codes after it are not printed on the package.
    """
    head = listing.split("*")[0] if "*" in listing else listing.split()[0]
    return matching.normalize_name(head)


def _open(path: Path) -> np.ndarray | None:
    try:
        with Image.open(path) as image:
            return np.asarray(image.convert("RGB"))
    except UnidentifiedImageError:
        return None


@lru_cache(maxsize=1)
def _brands() -> Session:
    """Reference records that hold every brand of the set, as a real service would."""
    listing = json.loads((_italian() / "medicines.json").read_text(encoding="utf-8"))
    session = empty_records()
    maker = Manufacturer(name="SAMPLE")
    for brand in sorted({brand_of(item["nome"]) for item in listing}):
        session.add(Medicine(medicine_name=brand, maker=maker, generic_name=brand))
    session.flush()
    return session


def _italian() -> Path:
    return sources.source("italian-otc").folder


def _verdict(brand: str, found: str | None) -> str:
    """Same family: ACTIGRIP for ACTIGRIP GIORNO NOTTE. The first five letters decide."""
    if found is None:
        return "none"
    if found == brand:
        return "right"
    return "family" if found[:5] == brand[:5] else "other"


def _read_name(job: tuple[str, str]) -> dict:
    file, listing = job
    pixels = _open(_italian() / "out" / file)
    if pixels is None:
        return {"opened": False}
    brand = brand_of(listing)
    result = ocr.read_package(pixels, SETTINGS)
    text = matching.normalize_name(" ".join(line.text for line in result.lines))
    joined, wanted = text.replace(" ", ""), brand.replace(" ", "")
    match = matching._match_name(_brands(), result, SETTINGS)
    found = match.medicine.medicine_name if match.medicine else None
    quality = assess_quality(pixels, SETTINGS)
    return {
        "opened": True,
        "printed": wanted in joined,
        "nearly": fuzz.partial_ratio(wanted, joined) >= 85 if joined else False,
        "cer": 1 - fuzz.partial_ratio(wanted, joined) / 100 if joined else 1.0,
        "identified": _verdict(brand, found),
        "status": str(match.status),
        "issues": [issue.code for issue in quality.issues],
        "brand": brand,
        "found": found,
    }


def names(options) -> dict:
    listing = json.loads((_italian() / "medicines.json").read_text(encoding="utf-8"))
    photos = sorted({item["immagine"]: item["nome"] for item in listing}.items())
    if options.count:
        chosen = np.random.default_rng(0).permutation(len(photos))[: options.count]
        photos = [photos[i] for i in sorted(chosen)]
    photos = [(file, name) for file, name in photos if (_italian() / "out" / file).is_file()]
    results = spread_out(_read_name, photos)
    opened = [r for r in results if r["opened"]]
    total = len(opened)
    codes = [code for r in opened for code in r["issues"]]
    return {
        "photos": total,
        "not_an_image": len(results) - total,
        "brands_in_records": len({brand_of(item["nome"]) for item in listing}),
        "brand_read_exactly": rate(sum(r["printed"] for r in opened), total),
        "brand_read_nearly": rate(sum(r["nearly"] for r in opened), total),
        "identified_right": rate(sum(r["identified"] == "right" for r in opened), total),
        "identified_family": rate(sum(r["identified"] == "family" for r in opened), total),
        "identified_other": rate(sum(r["identified"] == "other" for r in opened), total),
        "not_identified": rate(sum(r["identified"] == "none" for r in opened), total),
        "brand_read_despite": {
            code: rate(sum(r["nearly"] for r in opened if code in r["issues"]), codes.count(code))
            for code in sorted(set(codes))
        },
        "confused": [[r["brand"], r["found"]] for r in opened if r["identified"] == "other"][:40],
    }


# --- Text on drawn boxes ----------------------------------------------------------------


def _drawn(seed: int, *, hard: bool, short_side: int = 1200):
    rng = np.random.default_rng(seed)
    box = drawn_boxes.random_box(rng)
    return box, drawn_boxes.draw(box, rng, hard=hard, short_side=short_side)


def _as_the_app_reads(pixels: np.ndarray) -> ocr.OcrResult:
    found = verification.detection.detect_package(pixels, SETTINGS)
    return verification._read_text(pixels, found, SETTINGS)


def _same_month(read: ocr.DateField | None, printed) -> bool:
    return read is not None and (read.value.year, read.value.month) == (printed.year, printed.month)


def _compare(box: drawn_boxes.Box, lines, read: ocr.OcrResult) -> dict:
    """Error rates compare each printed line with the line read that is closest to it."""
    read_lines = [line.text for line in read.lines] or [""]
    characters = words = wrong_characters = wrong_words = 0
    for line in lines:
        closest = min(read_lines, key=lambda text: Levenshtein.distance(line, text))
        characters += len(line)
        wrong_characters += min(len(line), Levenshtein.distance(line, closest))
        words += len(line.split())
        wrong_words += min(len(line.split()), Levenshtein.distance(line.split(), closest.split()))
    expiry_right = _same_month(read.expiry_date, box.expires)
    all_names = {matching.normalize_name(line.text) for line in read.name_candidates}
    return {
        "characters": characters,
        "wrong_characters": wrong_characters,
        "words": words,
        "wrong_words": wrong_words,
        "name": matching.normalize_name(box.name) in all_names,
        "batch": read.batch_number is not None and read.batch_number.value == box.batch,
        "mfg": _same_month(read.manufacturing_date, box.made),
        "expiry": expiry_right,
        "batch_wrong": read.batch_number is not None and read.batch_number.value != box.batch,
        "expiry_wrong": read.expiry_date is not None and not expiry_right,
    }


def _read_drawn(job: tuple[int, bool, int]) -> dict:
    seed, hard, short_side = job
    box, photo = _drawn(seed, hard=hard, short_side=short_side)
    return _compare(box, photo.lines, _as_the_app_reads(photo.pixels))


def _text_summary(results: list[dict]) -> dict:
    def total(key: str) -> int:
        return sum(r[key] for r in results)

    count = len(results)
    fields = ("name", "batch", "mfg", "expiry")
    return {
        "photos": count,
        "cer": round(total("wrong_characters") / total("characters"), 4),
        "wer": round(total("wrong_words") / total("words"), 4),
        **{field: rate(total(field), count) for field in fields},
        "all_four": rate(sum(all(r[f] for f in fields) for r in results), count),
        "batch_wrong": rate(total("batch_wrong"), count),
        "expiry_wrong": rate(total("expiry_wrong"), count),
    }


def text(options) -> dict:
    count = options.count or 60
    jobs = [(seed, hard, 1200) for hard in (False, True) for seed in range(count)]
    results = spread_out(_read_drawn, jobs)
    return {"clear": _text_summary(results[:count]), "hard": _text_summary(results[count:])}


def size(options) -> dict:
    count, sides = options.count or 30, (240, 320, 400, 480, 640, 960)
    jobs = [(seed, False, side) for side in sides for seed in range(1000, 1000 + count)]
    results = spread_out(_read_drawn, jobs)
    return {
        str(side): _text_summary(results[index * count : (index + 1) * count])
        for index, side in enumerate(sides)
    }


SHARPNESS_STEPS = (0, 5, 10, 15, 20, 25, 40, 60, 100, 200, 100_000)


def _shaken(pixels: np.ndarray, length: int, angle: float) -> np.ndarray:
    """As if the phone moved by `length` pixels while the photo was taken."""
    kernel = np.zeros((length, length), np.float32)
    kernel[length // 2] = 1
    turn = cv2.getRotationMatrix2D(((length - 1) / 2, (length - 1) / 2), angle, 1)
    kernel = cv2.warpAffine(kernel, turn, (length, length))
    return cv2.filter2D(pixels, -1, kernel / kernel.sum())


def _read_blurred(job: tuple[int, bool, float, int]) -> dict:
    seed, hard, sigma, shake = job
    box, photo = _drawn(seed, hard=hard)
    pixels = photo.pixels
    if sigma or shake:
        rng = np.random.default_rng(seed)
        noise = rng.normal(0, 2, pixels.shape)
        if sigma:
            pixels = cv2.GaussianBlur(pixels, (0, 0), sigma)
        else:
            pixels = _shaken(pixels, shake, rng.uniform(0, 180))
        pixels = np.clip(pixels + noise, 0, 255).astype(np.uint8)
    pixels = np.asarray(Image.open(BytesIO(_jpeg(pixels))))
    result = _compare(box, photo.lines, _as_the_app_reads(pixels))
    return {**result, "sharpness": assess_quality(pixels, SETTINGS).sharpness}


def blur(options) -> dict:
    count, sigmas, shakes = options.count or 12, (0, 1, 1.5, 2, 2.5, 3, 4, 5), (7, 13, 21, 35)
    seeds = range(2000, 2000 + count)
    unfocused = [(seed, seed % 2 == 1, sigma, 0) for sigma in sigmas for seed in seeds]
    shaken = [(seed, seed % 2 == 1, 0, shake) for shake in shakes for seed in seeds]
    results = spread_out(_read_blurred, unfocused + shaken)

    def by_sharpness(part: list[dict]) -> dict:
        return {
            f"{low:g} to {high:g}": _text_summary(group)
            for low, high in pairwise(SHARPNESS_STEPS)
            if (group := [r for r in part if low <= r["sharpness"] < high])
        }

    return {
        "unfocused": by_sharpness(results[: len(unfocused)]),
        "shaken": by_sharpness(results[len(unfocused) :]),
    }


# --- Whole checks -------------------------------------------------------------------------

RECORDS = 60
CASES = {
    "matches the record": "APPEARS_GENUINE",
    "wrong expiry date": "SUSPICIOUS",
    "wrong manufacturing date": "SUSPICIOUS",
    "batch of another medicine": "SUSPICIOUS",
    "misspelled name": "SUSPICIOUS",
    "expired, matches the record": "APPEARS_GENUINE",
    "batch not in the records": "UNABLE_TO_VERIFY",
    "medicine not in the records": "UNABLE_TO_VERIFY",
    "blurry photo": "UNABLE_TO_VERIFY",
    "no package": "UNABLE_TO_VERIFY",
}


def empty_records() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


@lru_cache(maxsize=1)
def _records() -> tuple[Session, list[drawn_boxes.Box]]:
    rng, session, boxes, taken = np.random.default_rng(99), empty_records(), [], set()
    maker = Manufacturer(name="SAMPLE")
    while len(boxes) < RECORDS:
        box = drawn_boxes.random_box(rng)
        if box.name in taken:
            continue
        taken.add(box.name)
        boxes.append(box)
        medicine = Medicine(medicine_name=box.name, maker=maker, generic_name="SAMPLE")
        session.add(medicine)
        session.flush()
        for recorded in (box, _expired(box)):
            session.add(
                MedicineBatch(
                    medicine_id=medicine.medicine_id,
                    batch_number=recorded.batch,
                    manufacturing_date=recorded.made,
                    expiry_date=recorded.expires,
                )
            )
    session.commit()
    return session, boxes


def _expired(box: drawn_boxes.Box) -> drawn_boxes.Box:
    """Another batch of the same medicine, made four years earlier."""
    return replace(drawn_boxes.with_dates(box, made=-48, expires=-48), batch=f"OLD{box.batch}")


def _misspelled(name: str, rng: np.random.Generator) -> str:
    """One letter in the middle replaced by one that looks different."""
    place = int(rng.integers(2, name.index(" ") - 1))
    wrong = rng.choice([letter for letter in "aefkmprtuwx" if letter != name[place].lower()])
    return f"{name[:place]}{wrong}{name[place + 1 :]}"


def _photo_of(case: str, index: int, hard: bool) -> np.ndarray:
    _, boxes = _records()
    rng = np.random.default_rng((index, hard, list(CASES).index(case)))
    box = boxes[index % RECORDS]
    if case == "no package":
        return drawn_boxes.empty_table(rng)
    if case == "wrong expiry date":
        box = drawn_boxes.with_dates(box, expires=int(rng.choice([6, 12, 24])))
    elif case == "wrong manufacturing date":
        box = drawn_boxes.with_dates(box, made=-int(rng.choice([2, 6, 12])))
    elif case == "batch of another medicine":
        box = replace(box, batch=boxes[(index + 7) % RECORDS].batch)
    elif case == "misspelled name":
        box = replace(box, name=_misspelled(box.name, rng))
    elif case == "expired, matches the record":
        box = _expired(box)
    elif case == "batch not in the records":
        box = replace(box, batch=f"ZZ{rng.integers(10000, 99999)}")
    elif case == "medicine not in the records":
        fresh = drawn_boxes.random_box(rng)
        box = replace(fresh, name=f"Quv{fresh.name[3:]}")
    pixels = drawn_boxes.draw(box, rng, hard=hard).pixels
    if case == "blurry photo":
        pixels = cv2.GaussianBlur(pixels, (0, 0), 5)
    return pixels


def _jpeg(pixels: np.ndarray, quality: int = 88) -> bytes:
    data = BytesIO()
    Image.fromarray(pixels).save(data, "JPEG", quality=quality)
    return data.getvalue()


def _check(job: tuple[str, int, bool]) -> dict:
    """Everything the API does for an upload, except storing the result."""
    case, index, hard = job
    session, boxes = _records()
    image = prepare_upload(_jpeg(_photo_of(case, index, hard)), SETTINGS)
    evidence, _ = verification.gather_evidence(image, SETTINGS, {})
    outcome = verification.assess(session, evidence, SETTINGS, {})
    decision, match = outcome.decision, evidence.match
    right = boxes[index % RECORDS].name
    return {
        "case": case,
        "hard": hard,
        "status": str(decision.status),
        "reason": decision.reason,
        "expired": outcome.expired,
        "record_found": bool(match and match.batch and match.batch.medicine.medicine_name == right),
    }


def decisions(options) -> dict:
    count = options.count or 20
    jobs = [(case, i, hard) for case in CASES for hard in (False, True) for i in range(count)]
    results = spread_out(_check, jobs)

    def summary(part: list[dict]) -> dict:
        conflict = [r for r in part if CASES[r["case"]] == "SUSPICIOUS"]
        others = [r for r in part if CASES[r["case"]] != "SUSPICIOUS"]
        good = [r for r in part if CASES[r["case"]] == "APPEARS_GENUINE"]
        recorded = [r for r in part if r["case"] in list(CASES)[:3]]
        expired = [r for r in part if r["case"].startswith("expired")]

        def share(rows: list[dict], status: str) -> dict:
            return rate(sum(r["status"] == status for r in rows), len(rows))

        return {
            "record_found": rate(sum(r["record_found"] for r in recorded), len(recorded)),
            "sensitivity": share(conflict, "SUSPICIOUS"),
            "conflict_called_genuine": share(conflict, "APPEARS_GENUINE"),
            "false_alerts": share(others, "SUSPICIOUS"),
            "false_alerts_on_matching": share(good, "SUSPICIOUS"),
            "inconclusive_on_readable": share(good + conflict, "UNABLE_TO_VERIFY"),
            "expired_noticed": rate(sum(r["expired"] for r in expired), len(expired)),
            "genuine_without_match": share([r for r in others if r not in good], "APPEARS_GENUINE"),
        }

    table = {}
    for case, expected in CASES.items():
        rows = [r for r in results if r["case"] == case]
        statuses = [r["status"] for r in rows]
        table[case] = {
            "expected": expected,
            **{status: statuses.count(status) for status in dict.fromkeys(CASES.values())},
            "reasons": {
                reason: sum(r["reason"] == reason for r in rows)
                for reason in sorted({r["reason"] for r in rows})
            },
        }
    return {
        "records": RECORDS,
        "cases": table,
        "all": summary(results),
        "clear": summary([r for r in results if not r["hard"]]),
        "hard": summary([r for r in results if r["hard"]]),
    }


# --- Time and memory ------------------------------------------------------------------------


def speed(options) -> dict:
    """One check after another in one process, as the API does it."""
    import psutil

    process, session = psutil.Process(), _records()[0]

    def megabytes() -> int:
        return round(process.memory_info().rss / 2**20)

    before = megabytes()
    started = time.perf_counter()
    verification.warm_up(SETTINGS)
    loading, loaded = time.perf_counter() - started, megabytes()
    count, groups = options.count or 20, {}
    for name, width in (("2 MP photo", 1600), ("12 MP phone photo", 4000)):
        runs, peak = [], loaded
        for index in range(count):
            pixels = _photo_of("matches the record", index, hard=False)
            if width != pixels.shape[1]:
                pixels = cv2.resize(pixels, (width, width * 3 // 4), interpolation=cv2.INTER_CUBIC)
            data, timings = _jpeg(pixels), {}
            started = time.perf_counter()
            image = prepare_upload(data, SETTINGS)
            timings["prepare"] = round((time.perf_counter() - started) * 1000)
            evidence, _ = verification.gather_evidence(image, SETTINGS, timings)
            verification.assess(session, evidence, SETTINGS, timings)
            timings["total"] = round((time.perf_counter() - started) * 1000)
            runs.append(timings)
            peak = max(peak, megabytes())
        groups[name] = {
            "checks": count,
            "median_ms": {
                step: round(statistics.median(run[step] for run in runs)) for step in runs[0]
            },
            "slowest_in_20_ms": round(float(np.percentile([run["total"] for run in runs], 95))),
            "memory_mb": peak,
        }
    return {
        "cores": psutil.cpu_count(),
        "ram_gb": round(psutil.virtual_memory().total / 2**30),
        "seconds_to_load_models": round(loading, 1),
        "memory_before_models_mb": before,
        "memory_with_models_mb": loaded,
        "photos": groups,
    }


# --- Your own photos ----------------------------------------------------------------------------


def own(options) -> dict:
    if not options.folder:
        raise SystemExit("Say where the photos are: npm run evaluate -- own path/to/photos")
    with (ROOT / "datasets/own_ocr_test/labels.csv").open(encoding="utf-8-sig") as file:
        labels = list(csv.DictReader(file))
    if not labels:
        raise SystemExit("datasets/own_ocr_test/labels.csv is empty. Fill it in by eye first.")
    hits = {field: [] for field in ("name", "batch", "mfg", "expiry")}
    missing, issues = [], []
    for row in labels:
        path = options.folder / row["file"]
        pixels = _open(path) if path.is_file() else None
        if pixels is None:
            missing.append(row["file"])
            continue
        issues += [i.code for i in assess_quality(pixels, SETTINGS).issues]
        read = _as_the_app_reads(pixels)
        if row["name"]:
            candidates = {matching.normalize_name(line.text) for line in read.name_candidates}
            hits["name"].append(matching.normalize_name(row["name"]) in candidates)
        if row["batch"]:
            value = read.batch_number.value if read.batch_number else None
            hits["batch"].append(value == ocr.normalize_batch(row["batch"]))
        for field, found in (("mfg", read.manufacturing_date), ("expiry", read.expiry_date)):
            if row[field]:
                printed = ocr.parse_date(row[field], end_of_month=field == "expiry")
                if printed is None:
                    raise SystemExit(f"{row['file']}: the {field} date {row[field]!r} is unclear.")
                hits[field].append(_same_month(found, printed[1]))
    return {
        "photos": len(labels) - len(missing),
        "missing": len(missing),
        **{field: rate(sum(values), len(values)) for field, values in hits.items()},
        "quality_issues": {code: issues.count(code) for code in sorted(set(issues))},
    }


MEASUREMENTS = {
    "names": names,
    "text": text,
    "size": size,
    "blur": blur,
    "decisions": decisions,
    "speed": speed,
    "own": own,
}


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("what", choices=[*MEASUREMENTS, "report"])
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--count", type=int, help="how many photos per group")
    options = parser.parse_args(arguments)
    if options.what != "report":
        started = time.monotonic()
        result = MEASUREMENTS[options.what](options)
        given = " ".join([options.what, *([f"--count {options.count}"] if options.count else [])])
        details = run_details(f"npm run evaluate -- {given}")
        details["seconds"] = round(time.monotonic() - started)
        save_json(RESULTS / f"{options.what}.json", {"run": details, "result": result})
        short = re.sub(r"\n\s+", " ", json.dumps(result, indent=1))
        print(short[:6000])
    from evaluation_report import write_report

    write_report(RESULTS, ROOT / "docs" / "EVALUATION.md")


if __name__ == "__main__":
    main()
