"""Measures the quality checks on computer-drawn photos, to choose and re-check the limits.

Run from the repo root: python scripts/measure_quality.py
To try real photos, pass a folder: python scripts/measure_quality.py path/to/photos
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tests")]

import sample_images as s  # noqa: E402
from app.config import Settings  # noqa: E402
from app.services.quality import assess_quality  # noqa: E402

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)
SEEDS = 24
LARGE_SEEDS = 8  # 12 MP photos are slow to draw
VARIANTS = {
    "good": lambda p: p,
    "good, 12 MP phone size": None,
    "good, package far away": None,
    "slightly soft (sigma 1.5)": lambda p: s.blurred(p, 1.5),
    "blurry (sigma 3)": lambda p: s.blurred(p, 3),
    "blurry (sigma 6)": lambda p: s.blurred(p, 6),
    "motion blur (35 px)": s.motion_blurred,
    "noisy but sharp": lambda p: s.noisy(p),
    "blurry (sigma 6) and noisy": lambda p: s.noisy(s.blurred(p, 6)),
    "dim room (40% light)": lambda p: s.darkened(p, 0.4),
    "very dark (15% light)": s.darkened,
    "washed out": s.washed_out,
    "glare on the box": s.with_glare,
}


def _far_away(seed: int) -> np.ndarray:
    box = s.package_photo(seed, 800, 600)
    photo = np.full((1200, 1600, 3), 150, np.uint8)
    photo[300:900, 400:1200] = box
    return photo


def _measure(job: tuple[str, int]) -> tuple[str, object]:
    name, seed = job
    if name.endswith("phone size"):
        photo = s.package_photo(seed, 4000, 3000)
    elif name.endswith("far away"):
        photo = _far_away(seed)
    else:
        photo = VARIANTS[name](s.package_photo(seed))
    jpeg = Image.open(BytesIO(s.to_bytes(photo, quality=85)))
    return name, assess_quality(np.asarray(jpeg), SETTINGS)


def _measure_file(path: Path) -> tuple[str, object]:
    picture = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return path.name, assess_quality(np.asarray(picture), SETTINGS)


def main() -> None:
    if len(sys.argv) > 1:
        files = [
            p for p in Path(sys.argv[1]).iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
        ]
        results = map(_measure_file, sorted(files))
    else:
        jobs = [
            (name, seed)
            for name in VARIANTS
            for seed in range(LARGE_SEEDS if name.endswith("phone size") else SEEDS)
        ]
        with ProcessPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_measure, jobs, chunksize=4))

    groups: dict[str, list] = {}
    for name, report in results:
        groups.setdefault(name, []).append(report)

    print("| Photos | Count | Sharpness | Brightness | Contrast | Glare | Refused | Issues found |")
    print("|---|---|---|---|---|---|---|---|")
    for name, reports in groups.items():
        spans = [
            f"{min(values):g} to {max(values):g}"
            for metric in ("sharpness", "brightness", "contrast", "glare_ratio")
            for values in [[getattr(r, metric) for r in reports]]
        ]
        codes = [issue.code for r in reports for issue in r.issues]
        found = ", ".join(f"{code} {codes.count(code)}" for code in sorted(set(codes))) or "none"
        refused = sum(not r.usable for r in reports)
        print(f"| {name} | {len(reports)} | {' | '.join(spans)} | {refused} | {found} |")


if __name__ == "__main__":
    main()
