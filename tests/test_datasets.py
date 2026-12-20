"""The dataset tools, on small made-up sources. Nothing is downloaded."""

import csv
import json
import zipfile
from collections import defaultdict

import cv2
import download
import numpy as np
import prepare
import pytest
import sources
import stats
import synthesize
import yaml
from PIL import Image
from sources import Source


@pytest.fixture
def raw(tmp_path, monkeypatch):
    folder = tmp_path / "raw"
    folder.mkdir()
    monkeypatch.setattr(sources, "RAW_DIR", folder)
    return folder


def picture(seed: int, size=(160, 120)) -> Image.Image:
    """Large random patches, so two seeds never look alike."""
    patches = np.random.default_rng(seed).integers(0, 255, (6, 8, 3)).astype(np.uint8)
    return Image.fromarray(cv2.resize(patches, size, interpolation=cv2.INTER_CUBIC))


def yolo_source(slug: str, use: str, names: list[str]) -> Source:
    item = Source(slug, use, f"https://universe.roboflow.com/someone/{slug}")
    (item.folder / "train" / "images").mkdir(parents=True)
    (item.folder / "train" / "labels").mkdir()
    card = {"names": names, "roboflow": {"license": "CC BY 4.0"}}
    (item.folder / "data.yaml").write_text(yaml.safe_dump(card))
    (item.folder / "source.json").write_text("{}")
    return item


def add(item: Source, stem: str, seed: int, labels: str | None = "0 0.5 0.5 0.4 0.4") -> None:
    picture(seed).save(item.folder / "train" / "images" / f"{stem}.jpg", quality=95)
    if labels is not None:
        (item.folder / "train" / "labels" / f"{stem}.txt").write_text(labels)


def manifest(folder) -> list[dict]:
    with (folder / "manifest.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def authenticity(slug: str, per_class: int, first_seed: int) -> Source:
    item = Source(slug, "authenticity", f"https://universe.roboflow.com/someone/{slug}")
    for number, name in enumerate(["Authentic", "Fake", "Unlabeled"]):
        folder = item.folder / "train" / name
        folder.mkdir(parents=True)
        for index in range(per_class):
            picture(first_seed + number * 100 + index).save(folder / f"{name}{index}.jpg")
    (item.folder / "source.json").write_text("{}")
    return item


# --- Preparing ---


def test_photos_of_one_session_never_land_in_two_splits(raw, tmp_path):
    item = yolo_source("frames", "package", ["box"])
    for video in range(12):
        for frame in range(4):
            add(item, f"clip{video}_mp4-{frame}_jpg.rf.{video}{frame}ab", video * 10 + frame)
    summary = prepare.prepare("package", [item], tmp_path / "out")
    splits = defaultdict(set)
    for row in manifest(tmp_path / "out" / "package"):
        splits[row["group"]].add(row["split"])
    assert len(splits) == 12
    assert all(len(used) == 1 for used in splits.values())
    assert set(summary["by_split"]) == {"train", "val", "test"}
    assert summary["by_split"]["train"] > summary["by_split"]["test"]


def test_the_split_is_the_same_every_time(raw, tmp_path):
    item = yolo_source("same", "package", ["box"])
    for index in range(20):
        add(item, f"photo{index}", index)
    prepare.prepare("package", [item], tmp_path / "a")
    prepare.prepare("package", [item], tmp_path / "b")
    assert manifest(tmp_path / "a" / "package") == manifest(tmp_path / "b" / "package")


def test_repeated_and_augmented_photos_are_dropped(raw, tmp_path):
    one = yolo_source("one", "package", ["box"])
    two = yolo_source("two", "package", ["pack"])
    for index in range(8):
        add(one, f"photo{index}_jpg.rf.aaa", index)
    add(one, "photo0_jpg.rf.bbb", 500)  # Roboflow's changed copy of photo0
    add(two, "copied", 3)  # the same picture in another dataset
    dropped = prepare.prepare("package", [one, two], tmp_path / "out")["dropped"]
    assert dropped["augmented copy made by Roboflow"] == 1
    assert dropped["photo that appears twice"] == 1


def test_bad_boxes_are_dropped_and_outlines_become_boxes(raw, tmp_path):
    item = yolo_source("boxes", "package", ["medicine box", "expiry date"])
    add(item, "outline", 1, "0 0.2 0.2 0.6 0.2 0.6 0.5 0.2 0.5")
    add(item, "over-the-edge", 2, "0 0.95 0.5 0.3 0.4")
    add(item, "tiny", 3, "0 0.5 0.5 0.001 0.4")
    add(item, "broken", 4, "0 0.5 nan 0.4 0.4\n7 0.5 0.5 0.4 0.4\nhello")
    add(item, "other-class", 5, "1 0.5 0.5 0.4 0.4")
    add(item, "nothing-there", 6, "")
    add(item, "no-label-file", 7, None)
    summary = prepare.prepare("package", [item], tmp_path / "out")
    labels = {
        file.stem.split("__")[1]: file.read_text()
        for file in (tmp_path / "out" / "package" / "labels").rglob("*.txt")
    }
    assert set(labels) == {"outline", "over-the-edge", "nothing-there"}
    assert [float(v) for v in labels["outline"].split()] == pytest.approx([0, 0.4, 0.35, 0.4, 0.3])
    assert [float(v) for v in labels["over-the-edge"].split()][1::2] == pytest.approx([0.9, 0.2])
    assert labels["nothing-there"] == ""
    assert summary["dropped"]["box too small or outside the photo"] == 1
    assert summary["dropped"]["unreadable label"] == 3
    assert summary["dropped"]["class not used: expiry date"] == 1
    assert summary["dropped"]["photo without a label file"] == 1


@pytest.mark.parametrize(
    ("use", "name", "expected"),
    [
        ("package", "Paracetamol-Box", "package"),
        ("package", "expiry", None),
        ("label", "EXP", "date"),
        ("label", "Manufacturing date", "date"),
        ("label", "lot_no", "batch"),
        ("label", "drug name", "name"),
        ("label", "qr code", None),
        ("authenticity", "Fake", "counterfeit"),
        ("authenticity", "Not Authentic", "counterfeit"),
        ("authenticity", "Real", "authentic"),
        ("authenticity", "Unlabeled", None),
    ],
)
def test_class_names_are_made_uniform(use, name, expected):
    assert prepare.target_class(use, name) == expected


@pytest.mark.parametrize(
    ("stem", "session"),
    [
        ("IMG_20240311_101500_jpg.rf.0a1b", "20240311"),
        ("IMG-20240311-WA0007", "20240311"),
        ("shelf_mp4-118_jpg.rf.77", "shelf"),
        ("box-01_png.rf.33", "box-01"),
    ],
)
def test_capture_sessions_come_from_the_file_name(stem, session):
    assert prepare.capture_session(stem) == session


def test_looks_can_come_from_folders_or_from_boxes(raw, tmp_path):
    folders = authenticity("folders", 10, 1000)
    boxes = yolo_source("drawn", "authenticity", ["fake", "real"])
    for index in range(8):
        add(boxes, f"pair{index}", 3000 + index, "0 0.25 0.5 0.4 0.8\n1 0.75 0.5 0.4 0.8")
    prepare.prepare("authenticity", [folders, boxes], tmp_path / "out")
    data = tmp_path / "out" / "authenticity"
    rows = manifest(data)
    assert {row["label"] for row in rows} == {"authentic", "counterfeit"}
    assert sum(row["source"] == "folders" for row in rows) == 20  # the unlabeled ones are gone
    pairs = [row for row in rows if row["source"] == "drawn"]
    assert len(pairs) == 16
    with Image.open(data / pairs[0]["file"]) as image:
        assert image.size == (64, 96)  # cut out, not the whole photo
    for row in rows:
        assert row["file"].startswith(f"{row['split']}/{row['label']}/")


# --- Synthetic counterfeits ---


def test_synthetic_photos_come_only_from_authentic_training_photos(raw, tmp_path):
    prepare.prepare("authenticity", [authenticity("set", 14, 5000)], tmp_path)
    data = tmp_path / "authenticity"
    before = {f: f.read_bytes() for s in ("val", "test") for f in (data / s).rglob("*.jpg")}
    made = synthesize.synthesize(data, per_photo=2)
    allowed = {
        r["file"] for r in manifest(data) if r["split"] == "train" and r["label"] == "authentic"
    }
    with (data / "synthetic.csv").open(encoding="utf-8") as file:
        log = list(csv.DictReader(file))
    assert made == len(log) == 2 * len(allowed)
    assert {row["made_from"] for row in log} == allowed
    assert all(json.loads(row["changes"]) for row in log)
    assert all((data / row["file"]).is_file() for row in log)
    assert {f: f.read_bytes() for s in ("val", "test") for f in (data / s).rglob("*.jpg")} == before


@pytest.mark.parametrize("change", synthesize.CHANGES.values(), ids=synthesize.CHANGES)
def test_each_change_alters_the_photo_but_not_its_size(change):
    pixels = np.asarray(picture(1))
    changed, details = change(pixels, np.random.default_rng(2))
    assert changed.shape == pixels.shape
    assert changed.dtype == np.uint8
    assert details
    assert (changed != pixels).any()


# --- Downloading ---


class Reply:
    def __init__(self, status=200, body=None):
        self.status_code, self._body, self.ok = status, body or {}, status < 400

    def json(self):
        return self._body


def test_a_roboflow_export_is_waited_for_then_installed(raw, tmp_path, monkeypatch):
    archive = tmp_path / "export.zip"
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("data.yaml", "names: [box]\nroboflow: {license: CC BY 4.0}\n")
        file.writestr("train/images/a.jpg", b"not checked here")
        file.writestr("train/labels/a.txt", "0 0.5 0.5 0.4 0.4")
        file.writestr("setup.py", "print('never unpacked')")
    item = Source("demo", "package", "https://universe.roboflow.com/someone/demo-1")
    calls = []

    def get(url, params=None, **_options):
        calls.append(url)
        if url == "https://files.example/export":
            return FileReply(archive)
        assert params == {"api_key": "secret-key"}
        if url.endswith("/someone/demo-1"):
            versions = [{"id": "someone/demo-1/2"}, {"id": "someone/demo-1/10"}]
            return Reply(body={"project": {"type": "object-detection"}, "versions": versions})
        ready = {"export": {"link": "https://files.example/export"}}
        return Reply(202, {"progress": 0.4}) if len(calls) < 3 else Reply(body=ready)

    monkeypatch.setattr(download.requests, "get", get)
    monkeypatch.setattr(download.time, "sleep", lambda _seconds: None)
    details = download.fetch_roboflow(item, "secret-key")
    assert calls[1].endswith("/someone/demo-1/10/yolov8")
    assert (details["version"], details["images"], details["license"]) == (10, 1, "CC BY 4.0")
    assert not (item.folder / "setup.py").exists()
    assert "secret-key" not in (item.folder / "source.json").read_text()


class FileReply:
    def __init__(self, path):
        self.raw = path.open("rb")

    def __enter__(self):
        return self

    def __exit__(self, *_details):
        self.raw.close()

    def raise_for_status(self):
        pass


def test_errors_never_show_the_key(monkeypatch):
    def fail(url, params=None, **_options):
        raise download.requests.ConnectionError(f"{url}?api_key={params['api_key']}")

    monkeypatch.setattr(download.requests, "get", fail)
    item = Source("demo", "package", "https://universe.roboflow.com/someone/demo")
    with pytest.raises(download.DownloadError) as caught:
        download.fetch_roboflow(item, "secret-key")
    assert "secret-key" not in str(caught.value)


@pytest.mark.parametrize(
    "name", ["../outside.jpg", "/root.jpg", "C:/windows.jpg", "a/..\\..\\b.jpg"]
)
def test_an_archive_cannot_write_outside_its_folder(raw, tmp_path, name):
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr(name, b"x")
    item = Source("bad", "package", "https://universe.roboflow.com/someone/bad")
    with pytest.raises(download.DownloadError, match="unsafe"):
        download.install(item, archive)
    assert not item.folder.exists()


def test_without_a_key_the_addresses_are_printed(raw, monkeypatch, capsys):
    monkeypatch.setattr(download, "RAW_DIR", raw)
    monkeypatch.setattr(download, "api_key", lambda: None)
    monkeypatch.setattr("sys.argv", ["download.py", "--only", "counterfeit-cnn"])
    assert download.main() == 0
    printed = capsys.readouterr().out
    assert "ROBOFLOW_API_KEY is empty" in printed
    assert "https://universe.roboflow.com/counterfeit-paracetamol/counterfeit_cnn" in printed


def test_statistics_count_each_split(raw, tmp_path):
    prepare.prepare("authenticity", [authenticity("set", 10, 9000)], tmp_path)
    text = stats.set_tables(tmp_path)
    assert "20 photos" in text
    assert "| set | authentic | 7 | 2 | 1 |" in text or "| set | authentic | 7 | 1 | 2 |" in text
    assert "**Finding the package:** not prepared." in text
