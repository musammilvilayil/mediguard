"""Turns the downloaded sources into training sets: one layout, clean labels, honest splits.

Run from the repo root: python datasets/prepare.py [package] [label] [authenticity]

For every set it
- renames all classes to this project's own, and drops the ones that have no place in it
- drops boxes that cannot be right and photos that appear twice
- keeps photos of the same capture session and near-identical photos in the same split, so a
  test photo is never a slightly different copy of a training photo
- writes manifest.csv (where each file came from) and summary.json (what was dropped, and why)
"""

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml
from download import IMAGES
from PIL import Image, ImageOps
from sources import PROCESSED_DIR, SOURCES, Source

SPLITS = {"train": 0.70, "val": 0.15, "test": 0.15}
# Distance between 64-bit perceptual hashes, from 0 (same) to 64.
SAME_PHOTO = 3
SAME_SCENE = 8
MIN_SIDE = 0.01  # of the photo; smaller boxes are slips of the mouse
MIN_AREA = 0.0005

# First match wins. None drops the box or photo.
CLASSES: dict[str, list[tuple[str, str | None]]] = {
    # Any medicine package is simply a package. Boxes drawn around print are not packages.
    "package": [(r"name|date|exp|mfg|batch|lot\b|text|logo|barcode", None), (r"", "package")],
    "label": [
        (r"batch|\blot|b\.?\s?no", "batch"),
        (r"date|exp|mfg|mfd|manufact", "date"),
        (r"name|brand|drug|medicine", "name"),
    ],
    "authenticity": [
        (r"unlabel|unknown|background", None),
        (
            r"fake|counterfeit|conterfeit|falsified|not[\s_-]*(real|genuine|authentic)",
            "counterfeit",
        ),
        (r"authentic|real|genuine|original", "authentic"),
    ],
}
NAMES = {
    "package": ["package"],
    "label": ["name", "batch", "date"],
    "authenticity": ["authentic", "counterfeit"],
}


@dataclass
class Photo:
    source: str
    path: Path
    # (class, centre x, centre y, width, height) as shares of the photo
    boxes: list[tuple[str, float, float, float, float]] = field(default_factory=list)
    label: str | None = None  # authenticity only
    crop: tuple[float, float, float, float] | None = None
    hash: int = 0
    group: str = ""
    split: str = ""

    @property
    def session(self) -> str:
        return f"{self.source}/{capture_session(self.path.stem)}"


def target_class(use: str, name: str) -> str | None:
    for pattern, target in CLASSES[use]:
        if re.search(pattern, name, re.IGNORECASE):
            return target
    return None


def original_stem(stem: str) -> str:
    """Roboflow names each augmented copy <original>_jpg.rf.<random>."""
    return re.sub(r"_(jpe?g|png|webp|bmp)$", "", stem.split(".rf.")[0], flags=re.IGNORECASE)


def capture_session(stem: str) -> str:
    """Photos taken in one go: frames of one video, or phone photos of the same day."""
    stem = original_stem(stem)
    if video := re.match(r"(.+?)_(?:mp4|mov|avi)[-_]?\d+", stem, re.IGNORECASE):
        return video[1]
    if day := re.match(
        r"(?:IMG|PXL|WhatsApp[-_ ]Image)[-_ ]?(20\d\d[-_]?\d\d[-_]?\d\d)", stem, re.I
    ):
        return re.sub(r"\D", "", day[1])
    return stem


def read_box(line: str, names: list[str], use: str, dropped: Counter) -> tuple | None:
    """One label line: a class and a box, or a class and the corners of an outline."""
    parts = line.split()
    try:
        name, numbers = names[int(parts[0])], [float(value) for value in parts[1:]]
    except (ValueError, IndexError):
        dropped["unreadable label"] += 1
        return None
    if len(numbers) >= 6 and len(numbers) % 2 == 0:
        xs, ys = numbers[0::2], numbers[1::2]
    elif len(numbers) == 4:
        x, y, w, h = numbers
        xs, ys = [x - w / 2, x + w / 2], [y - h / 2, y + h / 2]
    else:
        dropped["unreadable label"] += 1
        return None
    if not all(math.isfinite(value) for value in numbers):
        dropped["unreadable label"] += 1
        return None
    target = target_class(use, name)
    if target is None:
        dropped[f"class not used: {name}"] += 1
        return None
    left, right = (min(1.0, max(0.0, edge)) for edge in (min(xs), max(xs)))
    top, bottom = (min(1.0, max(0.0, edge)) for edge in (min(ys), max(ys)))
    w, h = right - left, bottom - top
    if w < MIN_SIDE or h < MIN_SIDE or w * h < MIN_AREA:
        dropped["box too small or outside the photo"] += 1
        return None
    return target, (left + right) / 2, (top + bottom) / 2, w, h


def read_source(item: Source, dropped: Counter) -> list[Photo]:
    images = sorted(file for file in item.folder.rglob("*") if file.suffix.lower() in IMAGES)
    card = next(iter(item.folder.rglob("data.yaml")), None)
    if card is None:
        return _read_class_folders(item, images, dropped)
    names = (yaml.safe_load(card.read_text(encoding="utf-8")) or {}).get("names") or []
    names = [str(n) for n in (names.values() if isinstance(names, dict) else names)]
    photos = []
    for image in images:
        labels = image.parent.parent / "labels" / f"{image.stem}.txt"
        if not labels.is_file():
            dropped["photo without a label file"] += 1
            continue
        lines = [line for line in labels.read_text(encoding="utf-8").splitlines() if line.strip()]
        found = [read_box(line, names, item.use, dropped) for line in lines]
        boxes = [box for box in found if box]
        if item.use == "authenticity":
            photos += [Photo(item.slug, image, label=box[0], crop=box[1:]) for box in boxes]
        elif boxes or not lines:  # no lines at all means "nothing to find here", which is useful
            photos.append(Photo(item.slug, image, boxes))
        else:
            dropped["photo left without a usable box"] += 1
    return photos


def _read_class_folders(item: Source, images: list[Path], dropped: Counter) -> list[Photo]:
    photos = []
    for image in images:
        label = target_class(item.use, image.parent.name) if item.use == "authenticity" else None
        if label is None:
            dropped[f"class not used: {image.parent.name}"] += 1
        else:
            photos.append(Photo(item.slug, image, label=label))
    return photos


def open_photo(photo: Photo) -> Image.Image:
    with Image.open(photo.path) as image:
        upright = ImageOps.exif_transpose(image).convert("RGB")
    if photo.crop is None:
        return upright
    x, y, w, h = photo.crop
    left, top = round((x - w / 2) * upright.width), round((y - h / 2) * upright.height)
    right, bottom = round((x + w / 2) * upright.width), round((y + h / 2) * upright.height)
    return upright.crop((left, top, max(right, left + 1), max(bottom, top + 1)))


def add_hashes(photos: list[Photo], dropped: Counter) -> list[Photo]:
    import imagehash

    def measure(photo: Photo) -> bool:
        try:
            photo.hash = int(str(imagehash.phash(open_photo(photo))), 16)
            return True
        except (OSError, ValueError, Image.DecompressionBombError):
            return False

    with ThreadPoolExecutor(4) as pool:
        readable = list(pool.map(measure, photos))
    dropped["damaged photo"] += readable.count(False)
    return [photo for photo, ok in zip(photos, readable, strict=True) if ok]


def remove_repeats_and_group(photos: list[Photo], dropped: Counter) -> list[Photo]:
    """Keeps one of each photo. Sets .group so that photos that belong together stay together."""
    first_copies: dict[tuple, Photo] = {}
    for photo in photos:  # sorted by name, so the result is the same every time
        key = (photo.source, original_stem(photo.path.stem), photo.crop)
        if key in first_copies:
            dropped["augmented copy made by Roboflow"] += 1
        else:
            first_copies[key] = photo
    photos = list(first_copies.values())

    hashes = np.array([photo.hash for photo in photos], dtype=np.uint64)
    parent = list(range(len(photos)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    repeated: set[int] = set()
    sessions: dict[str, int] = {}
    for i, photo in enumerate(photos):
        parent[root(i)] = root(sessions.setdefault(photo.session, i))
        distances = np.bitwise_count(hashes[:i] ^ hashes[i])
        for j in np.flatnonzero(distances <= SAME_SCENE):
            parent[root(i)] = root(int(j))
            # Two packages cut from one photo are different, however alike they look.
            same = distances[j] <= SAME_PHOTO and photos[j].path != photo.path
            if same and int(j) not in repeated:
                repeated.add(i)
    for i, photo in enumerate(photos):
        photo.group = photos[root(i)].session
    dropped["photo that appears twice"] += len(repeated)
    return [photo for i, photo in enumerate(photos) if i not in repeated]


def assign_splits(photos: list[Photo]) -> None:
    """70/15/15 within each source and class, whole groups only, the same on every computer."""
    groups: dict[str, list[Photo]] = defaultdict(list)
    for photo in photos:
        groups[photo.group].append(photo)
    strata: dict[tuple, list[str]] = defaultdict(list)
    for name, members in groups.items():
        commonest = Counter((p.source, p.label) for p in members).most_common(1)[0][0]
        strata[commonest].append(name)
    for names in strata.values():
        total = sum(len(groups[name]) for name in names)
        filled = dict.fromkeys(SPLITS, 0)
        names.sort(key=lambda n: (-len(groups[n]), hashlib.sha256(n.encode()).hexdigest()))
        for name in names:
            split = max(SPLITS, key=lambda s: SPLITS[s] * total - filled[s])
            filled[split] += len(groups[name])
            for photo in groups[name]:
                photo.split = split


def write_set(use: str, photos: list[Photo], dropped: Counter, target: Path) -> dict:
    shutil.rmtree(target, ignore_errors=True)
    rows, used = [], Counter()
    for photo in photos:
        safe_name = re.sub(r"[^\w-]+", "_", original_stem(photo.path.stem))
        stem = f"{photo.source}__{safe_name}"
        used[stem] += 1
        if used[stem] > 1:
            stem += f"-{used[stem]}"
        if use == "authenticity":
            file = target / photo.split / photo.label / f"{stem}.jpg"
            file.parent.mkdir(parents=True, exist_ok=True)
            open_photo(photo).save(file, quality=95, subsampling=0)
        else:
            file = target / "images" / photo.split / f"{stem}{photo.path.suffix.lower()}"
            labels = target / "labels" / photo.split / f"{stem}.txt"
            for folder in (file.parent, labels.parent):
                folder.mkdir(parents=True, exist_ok=True)
            _link(photo.path, file)
            lines = (
                f"{NAMES[use].index(name)} " + " ".join(f"{value:.6f}" for value in box)
                for name, *box in photo.boxes
            )
            labels.write_text("\n".join(lines), encoding="utf-8")
        rows.append(
            {
                "file": file.relative_to(target).as_posix(),
                "split": photo.split,
                "source": photo.source,
                "label": photo.label or "",
                "group": photo.group,
                "original": photo.path.as_posix(),
            }
        )
    with (target / "manifest.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    if use != "authenticity":
        config = {
            "path": target.as_posix(),
            **{split: f"images/{split}" for split in SPLITS},
            "names": dict(enumerate(NAMES[use])),
        }
        (target / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False), "utf-8")
    groups = Counter(photo.group for photo in photos)
    summary = {
        "photos": len(photos),
        "groups": len(groups),
        "largest_group": max(groups.values()),
        "by_split": dict(Counter(photo.split for photo in photos)),
        "by_source": dict(Counter(photo.source for photo in photos)),
        "dropped": {reason: count for reason, count in dropped.most_common() if count},
    }
    (target / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def _link(original: Path, copy: Path) -> None:
    """A second name for the same file where the disk allows it, so nothing is stored twice."""
    try:
        os.link(original, copy)
    except OSError:
        shutil.copyfile(original, copy)


def prepare(use: str, sources=SOURCES, processed: Path = PROCESSED_DIR) -> dict | None:
    present = [s for s in sources if s.use == use and (s.folder / "source.json").is_file()]
    dropped: Counter = Counter()
    photos = [photo for item in present for photo in read_source(item, dropped)]
    photos = remove_repeats_and_group(add_hashes(photos, dropped), dropped)
    if not photos:
        return None
    assign_splits(photos)
    return write_set(use, photos, dropped, processed / use)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("sets", nargs="*", metavar="SET", help=f"of {', '.join(NAMES)}")
    sets = parser.parse_args().sets or list(NAMES)
    if unknown := set(sets) - set(NAMES):
        parser.error(f"unknown set: {', '.join(sorted(unknown))}")
    ready = 0
    for use in sets:
        summary = prepare(use)
        if summary is None:
            print(f"{use}: nothing downloaded yet. Run: python datasets/download.py")
        else:
            ready += 1
            print(f"{use}: {json.dumps(summary, indent=2)}")
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
