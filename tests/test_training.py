"""The training scripts run from start to end on a handful of made-up photos.

The numbers they produce here mean nothing. What is tested is that a result file appears, that
the weights work in the app, and that a rule such as "never test on training photos" holds.
"""

import json

import cv2
import numpy as np
import pytest
import sources
from app.config import Settings
from app.services.classifier import classify
from test_datasets import authenticity, manifest, yolo_source
from training.common import binary_metrics

pytest.importorskip("torch")
SMALL = ["--epochs", "1", "--size", "64", "--device", "cpu"]


def settings(**values) -> Settings:
    return Settings(_env_file=None, jwt_secret="x" * 32, **values)


def test_metrics_match_a_worked_example():
    #        counterfeit: 0.9 0.6 0.4    authentic: 0.7 0.2 0.1 0.1
    result = binary_metrics([1, 1, 1, 0, 0, 0, 0], [0.9, 0.6, 0.4, 0.7, 0.2, 0.1, 0.1], 0.5)
    assert result["confusion"] == {"tp": 2, "fp": 1, "fn": 1, "tn": 3}
    assert result["precision"] == result["recall"] == result["f1"] == pytest.approx(0.6667)
    assert result["false_alarm_rate"] == 0.25
    assert result["roc_auc"] == pytest.approx(10 / 12, abs=1e-4)


def test_no_data_is_not_a_score_of_zero():
    result = binary_metrics([0, 0], [0.1, 0.2], 0.5)
    assert result["precision"] is result["recall"] is result["roc_auc"] is None
    assert result["false_alarm_rate"] == 0


def test_the_classifier_trains_and_its_weights_work_in_the_app(tmp_path, monkeypatch):
    import prepare
    import synthesize
    from training import train_cnn

    monkeypatch.setattr(sources, "RAW_DIR", tmp_path / "raw")
    made = [authenticity("one", 8, 1), authenticity("two", 8, 5001)]
    prepare.prepare("authenticity", made, tmp_path)
    data = tmp_path / "authenticity"
    extra = synthesize.synthesize(data)
    small = [
        "--from-scratch",
        "--synthetic",
        "--epochs",
        "1",
        "--size",
        "64",
        "--batch",
        "8",
        "--device",
        "cpu",
    ]
    weights = train_cnn.main(["--data", str(data), "--out", str(tmp_path / "runs"), *small])
    report = json.loads(weights.with_suffix(".json").read_text())
    rows = manifest(data)
    assert report["photos"]["train"] == sum(r["split"] == "train" for r in rows) + extra
    assert report["photos"]["test"] == sum(r["split"] == "test" for r in rows)
    assert set(report["test"]["by_source"]) == {"one", "two"}
    assert report["run"]["command"].startswith("npm run train -- cnn")

    photo = np.full((80, 120, 3), 128, np.uint8)
    result = classify(photo, settings(cnn_weights=weights))
    assert result.available
    assert 0 <= result.score <= 1
    assert result.arch == "efficientnet_b0"


def test_a_photo_is_prepared_the_same_way_in_training_and_in_the_app(tmp_path):
    from app.services import classifier
    from training.train_cnn import Photos

    pixels = np.random.default_rng(0).integers(0, 255, (90, 130, 3)).astype(np.uint8)
    cv2.imwrite(str(tmp_path / "a.png"), cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR))
    row = {"file": "a.png", "label": "authentic"}
    tensor, label = Photos(tmp_path, [row], 64, augment=False)[0]
    resized = cv2.resize(pixels, (64, 64), interpolation=cv2.INTER_AREA) / 255.0
    expected = ((resized - classifier._MEAN) / classifier._STD).transpose(2, 0, 1)
    assert np.allclose(tensor.numpy(), expected, atol=1e-5)
    assert label == 0


def test_leaving_a_source_out_keeps_it_and_its_groups_away(monkeypatch):
    from training import train_cnn

    rows = [
        {"source": s, "label": label, "split": split, "group": f"{s}-{label}-{split}", "file": ""}
        for s in ("one", "two")
        for label in ("authentic", "counterfeit")
        for split in ("train", "val", "test")
    ]
    rows[0]["group"] = rows[6]["group"] = "shared"
    seen = []

    def fit(_root, train, val, _options):
        seen.append(train + val)
        return None, []

    monkeypatch.setattr(train_cnn, "fit", fit)
    monkeypatch.setattr(train_cnn, "measure", lambda _m, _r, unseen, _o: {"photos": len(unseen)})
    results = train_cnn.leave_one_source_out(None, rows, None)
    assert results == {"one": {"photos": 6}, "two": {"photos": 6}}
    assert {row["source"] for row in seen[0]} == {"two"}
    assert "shared" not in {row["group"] for used in seen for row in used}


def test_the_detector_trains_and_works_in_the_app(tmp_path, monkeypatch):
    pytest.importorskip("ultralytics")
    import prepare
    from app.services.detection import detect_package
    from training import train_yolo

    monkeypatch.setattr(sources, "RAW_DIR", tmp_path / "raw")
    item = yolo_source("boxes", "package", ["box"])
    rng = np.random.default_rng(0)
    for index in range(14):
        photo = np.full((96, 96, 3), rng.integers(0, 90, 3), np.uint8)
        left, top = (int(v) for v in rng.integers(5, 40, 2))
        patch = cv2.resize(rng.integers(90, 255, (5, 5, 3)).astype(np.uint8), (44, 36))
        photo[top : top + 36, left : left + 44] = patch
        cv2.imwrite(str(item.folder / f"train/images/p{index}.jpg"), photo)
        box = ((left + 22) / 96, (top + 18) / 96, 44 / 96, 36 / 96)
        label = "0 " + " ".join(f"{value:.4f}" for value in box)
        (item.folder / f"train/labels/p{index}.txt").write_text(label)
    prepare.prepare("package", [item], tmp_path)
    small = [
        "--base",
        "yolov8n.yaml",
        "--epochs",
        "1",
        "--size",
        "64",
        "--batch",
        "4",
        "--workers",
        "0",
        "--device",
        "cpu",
    ]
    places = ["--data", str(tmp_path / "package"), "--out", str(tmp_path / "runs")]
    best = train_yolo.main([*places, *small])
    report = json.loads((tmp_path / "runs" / "package_yolov8n.json").read_text())
    assert set(report["test"]) == {"precision", "recall", "map50", "map50_95", "by_class"}
    assert report["test_by_source"]["boxes"]["photos"] == report["photos"]["test"]
    result = detect_package(np.zeros((96, 96, 3), np.uint8), settings(yolo_weights=best))
    assert result.method == "custom"
