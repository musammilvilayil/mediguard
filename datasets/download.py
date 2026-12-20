"""Downloads the public datasets into raw/<source>/, each with a source.json that says what it is.

Run from the repo root:
    python datasets/download.py                      everything that is not here yet
    python datasets/download.py --only counterfeit-cnn
    python datasets/download.py --from-zip counterfeit-cnn path/to/download.zip

Roboflow needs a free API key: put ROBOFLOW_API_KEY in .env. Without it those sources are
skipped, and the addresses for downloading by hand are printed.
"""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import time
import zipfile
from datetime import date
from pathlib import Path, PurePosixPath

import requests
import yaml
from sources import RAW_DIR, SOURCES, Source, source

API = "https://api.roboflow.com"
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
# Everything else in an archive is left out. Datasets are data, so nothing in them should run.
KEPT = IMAGES | {".txt", ".yaml", ".json", ".csv", ".md"}
MAX_UNPACKED = 30 * 1024**3


class DownloadError(Exception):
    """A reason the person can act on. It never contains the API key."""


def api_key() -> str | None:
    if key := os.environ.get("ROBOFLOW_API_KEY", "").strip():
        return key
    env = Path(__file__).resolve().parents[1] / ".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "ROBOFLOW_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    return None


def _ask(path: str, key: str) -> tuple[int, dict]:
    """One Roboflow API call. Errors are reworded, because requests puts the address, and with
    it the key, into its messages."""
    try:
        reply = requests.get(f"{API}/{path}", params={"api_key": key}, timeout=60)
        body = reply.json()
    except requests.RequestException as error:
        raise DownloadError(f"Roboflow could not be reached ({type(error).__name__})") from None
    if reply.status_code in (401, 403):
        raise DownloadError("Roboflow refused the API key, or this dataset is closed to it")
    if reply.status_code == 404:
        raise DownloadError("Roboflow has no such dataset. It may have been renamed or removed")
    if not reply.ok:
        raise DownloadError(f"Roboflow answered with status {reply.status_code}")
    return reply.status_code, body


def fetch_roboflow(item: Source, key: str, *, wait_seconds: int = 900) -> dict:
    _, body = _ask(item.path, key)
    versions = body.get("versions") or []
    if not versions:
        raise DownloadError("It has no published version, so there is nothing to export")
    # The version with the fewest changes made by Roboflow would be best, but only the number
    # is reliable. prepare.py groups augmented copies, so they cannot leak between splits.
    number = max(int(str(version["id"]).rsplit("/", 1)[-1]) for version in versions)
    kind = body.get("project", {}).get("type", "")
    file_format = "folder" if "classification" in kind else "yolov8"

    deadline = time.monotonic() + wait_seconds
    while True:
        status, body = _ask(f"{item.path}/{number}/{file_format}", key)
        link = (body.get("export") or {}).get("link")
        if link:
            break
        if status != 202 or time.monotonic() > deadline:
            raise DownloadError("The export did not become ready. Try again later")
        time.sleep(5)

    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "export.zip"
        try:
            with requests.get(link, stream=True, timeout=120) as reply:
                reply.raise_for_status()
                with archive.open("wb") as file:
                    shutil.copyfileobj(reply.raw, file, 1024 * 1024)
        except requests.RequestException as error:
            raise DownloadError(f"The download stopped ({type(error).__name__})") from None
        return install(item, archive, version=number, kind=kind)


def fetch_huggingface(item: Source) -> dict:
    from huggingface_hub import snapshot_download

    snapshot_download(
        item.path,
        repo_type="dataset",
        revision=item.revision,
        local_dir=item.folder,
        allow_patterns=[f"*{suffix}" for suffix in KEPT],
        max_workers=4,
    )
    return describe(item, version=item.revision)


def install(item: Source, archive: Path, *, version=None, kind: str = "") -> dict:
    """Unpacks into a new folder first, so a broken archive leaves nothing half done."""
    partial = item.folder.with_name(item.folder.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    try:
        unpack(archive, partial)
        if item.folder.exists():
            shutil.rmtree(item.folder)
        partial.rename(item.folder)
    finally:
        shutil.rmtree(partial, ignore_errors=True)
    digest = hashlib.sha256()
    with archive.open("rb") as file:
        while block := file.read(1024 * 1024):
            digest.update(block)
    return describe(item, version=version, kind=kind, sha256=digest.hexdigest())


def unpack(archive: Path, target: Path) -> None:
    with zipfile.ZipFile(archive) as files:
        entries = [entry for entry in files.infolist() if not entry.is_dir()]
        if sum(entry.file_size for entry in entries) > MAX_UNPACKED:
            raise DownloadError("The archive is larger than 30 GB when unpacked")
        for entry in entries:
            inside = PurePosixPath(entry.filename.replace("\\", "/"))
            if inside.is_absolute() or ".." in inside.parts or ":" in entry.filename:
                raise DownloadError(f"The archive has an unsafe path: {entry.filename!r}")
            if inside.suffix.lower() not in KEPT:
                continue
            place = target.joinpath(*inside.parts)
            place.parent.mkdir(parents=True, exist_ok=True)
            with files.open(entry) as content, place.open("wb") as file:
                shutil.copyfileobj(content, file)


def describe(item: Source, *, version=None, kind: str = "", sha256: str | None = None) -> dict:
    license_found, classes = _read_card(item.folder)
    details = {
        "name": item.path,
        "url": item.url,
        "use": item.use,
        "version": version,
        "kind": kind or None,
        "license": license_found or item.stated_license or "not stated",
        "license_source": "files"
        if license_found
        else "project plan"
        if item.stated_license
        else None,
        "images": sum(1 for file in item.folder.rglob("*") if file.suffix.lower() in IMAGES),
        "classes": classes,
        "downloaded": date.today().isoformat(),
        "sha256": sha256,
    }
    target = item.folder / "source.json"
    target.write_text(json.dumps(details, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return details


def _read_card(folder: Path) -> tuple[str | None, list[str]]:
    """The license and class names written in the dataset's own files."""
    found, classes = None, []
    for file in folder.rglob("data.yaml"):
        data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
        names = data.get("names") or []
        classes = [str(n) for n in (names.values() if isinstance(names, dict) else names)]
        found = (data.get("roboflow") or {}).get("license") or found
    for file in [*folder.glob("README*.txt"), *folder.glob("README.md")]:
        for line in file.read_text(encoding="utf-8", errors="replace").splitlines():
            name, _, value = line.partition(":")
            if name.strip().lower() == "license" and value.strip():
                found = found or value.strip()
    if not classes:  # one folder per class
        classes = sorted(
            {p.parent.name for p in folder.glob("*/*/*") if p.suffix.lower() in IMAGES}
        )
    return found, classes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--only", nargs="+", metavar="SOURCE", help="just these sources")
    parser.add_argument("--again", action="store_true", help="replace what is already here")
    parser.add_argument("--from-zip", nargs=2, metavar=("SOURCE", "ZIP"))
    options = parser.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if options.from_zip:
        details = install(source(options.from_zip[0]), Path(options.from_zip[1]))
        print(f"{details['name']}: {details['images']} images, license {details['license']}")
        return 0

    key, by_hand, failed = api_key(), [], 0
    for item in [source(slug) for slug in options.only] if options.only else SOURCES:
        if (item.folder / "source.json").is_file() and not options.again:
            print(f"{item.slug}: already here")
            continue
        if item.host == "roboflow" and (not key or item.note):
            by_hand.append(item)
            continue
        print(f"{item.slug}: downloading...", flush=True)
        try:
            details = (
                fetch_huggingface(item) if item.host == "huggingface" else fetch_roboflow(item, key)
            )
            print(f"  {details['images']} images, license {details['license']}")
        except Exception as error:
            reason = error if isinstance(error, DownloadError) else type(error).__name__
            print(f"  not downloaded. {reason}")
            failed += 1
    if by_hand:
        if not key:
            print("\nROBOFLOW_API_KEY is empty in .env, so these were skipped.")
        print("To add one by hand, download its zip (YOLOv8 format, or Folder for a classification")
        print("set), then run: python datasets/download.py --from-zip SOURCE file.zip\n")
        for item in by_hand:
            print(f"  {item.slug:24}{item.url}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
