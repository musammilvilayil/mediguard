"""Makes pretend counterfeits by damaging authentic TRAINING photos in ways copies often differ.

Run from the repo root, after prepare.py: python datasets/synthesize.py [--per-photo 1]

They go in their own folder, processed/authenticity/synthetic, and only train_cnn.py --synthetic
uses them, for training. Validation and test photos are never touched, because a model that
recognises these edits has not learned to recognise counterfeits. synthetic.csv lists what was
done to each photo.
"""

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from sources import PROCESSED_DIR


def _patch(rng, height: int, width: int, share=(0.2, 0.45)) -> tuple[slice, slice]:
    h, w = int(height * rng.uniform(*share)), int(width * rng.uniform(*share))
    top, left = int(rng.integers(0, height - h + 1)), int(rng.integers(0, width - w + 1))
    return slice(top, top + h), slice(left, left + w)


def colour_shift(pixels, rng):
    """Different inks: the whole package leans towards another colour."""
    gain = rng.uniform(0.78, 1.22, 3)
    return np.clip(pixels * gain, 0, 255).astype(np.uint8), {"gain": gain.round(3).tolist()}


def coarse_reprint(pixels, rng):
    """Scanned and printed again: fine detail is gone and the colours are fewer."""
    height, width = pixels.shape[:2]
    scale, levels = rng.uniform(0.25, 0.5), int(rng.integers(12, 32))
    small = (max(1, int(width * scale)), max(1, int(height * scale)))
    lost = cv2.resize(cv2.resize(pixels, small, interpolation=cv2.INTER_AREA), (width, height))
    step = 256 / levels
    result = np.clip(np.floor(lost / step) * step + step / 2, 0, 255).astype(np.uint8)
    return result, {"scale": round(scale, 3), "levels": levels}


def misplaced_print(pixels, rng):
    """One area is printed a little off its place, as with a badly aligned plate."""
    area = _patch(rng, *pixels.shape[:2])
    limit = max(2, round(min(pixels.shape[:2]) * 0.03))
    dx, dy = (int(v) for v in rng.integers(-limit, limit + 1, 2))
    result = pixels.copy()
    result[area] = np.roll(pixels[area], (dy, dx), axis=(0, 1))
    return result, {"dx": dx, "dy": dy, "top": area[0].start, "left": area[1].start}


def bent_artwork(pixels, rng):
    """The artwork is slightly the wrong shape, as when it is redrawn."""
    height, width = pixels.shape[:2]
    amount, waves = min(height, width) * rng.uniform(0.008, 0.02), rng.uniform(1.0, 2.5)
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    bend_x = x + (amount * np.sin(2 * np.pi * waves * y / height)).astype(np.float32)
    bend_y = y + (amount * np.sin(2 * np.pi * waves * x / width)).astype(np.float32)
    result = cv2.remap(pixels, bend_x, bend_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return result, {"pixels": round(float(amount), 2), "waves": round(waves, 2)}


def smeared_ink(pixels, rng):
    """Ink that ran in one area."""
    area = _patch(rng, *pixels.shape[:2])
    sigma = rng.uniform(1.5, 3.5)
    result = pixels.copy()
    result[area] = cv2.GaussianBlur(pixels[area], (0, 0), sigma)
    return result, {"sigma": round(sigma, 2), "top": area[0].start, "left": area[1].start}


CHANGES = {
    change.__name__: change
    for change in (colour_shift, coarse_reprint, misplaced_print, bent_artwork, smeared_ink)
}


def synthesize(data: Path, per_photo: int = 1) -> int:
    with (data / "manifest.csv").open(encoding="utf-8") as file:
        rows = [
            r for r in csv.DictReader(file) if r["split"] == "train" and r["label"] == "authentic"
        ]
    target = data / "synthetic"
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    log = []
    for row in rows:
        with Image.open(data / row["file"]) as image:
            original = np.asarray(image.convert("RGB"))
        for copy in range(per_photo):
            seed = int(hashlib.sha256(f"{row['file']}#{copy}".encode()).hexdigest()[:12], 16)
            rng = np.random.default_rng(seed)
            chosen = rng.choice(list(CHANGES), size=int(rng.integers(1, 4)), replace=False)
            pixels, done = original, []
            for name in chosen:
                pixels, details = CHANGES[name](pixels, rng)
                done.append({"change": str(name), **details})
            name = f"{Path(row['file']).stem}-{copy}.jpg"
            Image.fromarray(pixels).save(target / name, quality=95, subsampling=0)
            log.append(
                {
                    "file": f"synthetic/{name}",
                    "made_from": row["file"],
                    "source": row["source"],
                    "group": row["group"],
                    "seed": seed,
                    "changes": json.dumps(done),
                }
            )
    with (data / "synthetic.csv").open("w", newline="", encoding="utf-8") as file:
        fields = ["file", "made_from", "source", "group", "seed", "changes"]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(log)
    return len(log)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--per-photo", type=int, default=1, choices=range(1, 6))
    options = parser.parse_args()
    data = PROCESSED_DIR / "authenticity"
    if not (data / "manifest.csv").is_file():
        print("There is no authenticity set yet. Run download.py and prepare.py first.")
        return 1
    print(f"Made {synthesize(data, options.per_photo)} photos, for training only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
