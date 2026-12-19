from types import SimpleNamespace

import numpy as np
import pytest
import sample_images as s
from app.config import Settings
from app.services import detection
from app.services.detection import Box, detect_package


class FakeList(list):
    def tolist(self):
        return list(self)


def _fake_yolo(*found):
    """`found` is (box, confidence, class id)."""
    boxes = SimpleNamespace(
        xyxy=FakeList(f[0] for f in found),
        conf=FakeList(f[1] for f in found),
        cls=FakeList(f[2] for f in found),
    )
    names = {0: "package", 1: "person", 2: "book"}
    result = SimpleNamespace(boxes=boxes, names=names)
    return lambda _path: SimpleNamespace(predict=lambda *_args, **_kwargs: [result])


@pytest.fixture
def settings(tmp_path):
    def make(*files):
        for name in files:
            (tmp_path / name).write_bytes(b"weights")
        return Settings(
            _env_file=None,
            jwt_secret="x" * 32,
            yolo_weights=tmp_path / "custom.pt",
            yolo_generic_weights=tmp_path / "generic.pt",
        )

    return make


PIXELS = np.zeros((600, 800, 3), np.uint8)


def test_custom_model_result_is_used(settings, monkeypatch):
    fake = _fake_yolo(([10, 20, 300, 400], 0.6, 0), ([0, 0, 50, 50], 0.9, 0))
    monkeypatch.setattr(detection, "_load_yolo", fake)
    result = detect_package(PIXELS, settings("custom.pt", "generic.pt"))
    assert (result.method, result.package, result.confidence) == ("custom", Box(0, 0, 50, 50), 0.9)
    assert result.yolo_detected
    assert not result.rules_out_a_package


def test_custom_model_can_rule_out_a_package(settings, monkeypatch):
    monkeypatch.setattr(detection, "_load_yolo", _fake_yolo())
    result = detect_package(PIXELS, settings("custom.pt"))
    assert result.rules_out_a_package
    assert not result.yolo_detected


def test_generic_model_only_counts_box_like_objects(settings, monkeypatch):
    fake = _fake_yolo(([0, 0, 800, 600], 0.99, 1), ([100, 100, 500, 400], 0.5, 2))
    monkeypatch.setattr(detection, "_load_yolo", fake)
    result = detect_package(PIXELS, settings("generic.pt"))
    assert (result.method, result.label) == ("generic", "book")
    assert result.yolo_detected


def test_generic_model_finding_nothing_falls_back_and_rules_nothing_out(settings, monkeypatch):
    monkeypatch.setattr(detection, "_load_yolo", _fake_yolo(([0, 0, 9, 9], 0.9, 1)))
    result = detect_package(s.package_photo(0), settings("generic.pt"))
    assert result.method == "opencv"
    assert result.package is not None
    assert not result.yolo_detected
    assert not result.rules_out_a_package


def test_without_any_weights_the_print_is_found(settings):
    photo = np.full((1200, 1600, 3), 150, np.uint8)
    photo[300:900, 400:1200] = s.package_photo(0, 800, 600)
    result = detect_package(photo, settings())
    assert result.method == "opencv"
    assert 380 <= result.package.left < result.package.right <= 1220
    assert 280 <= result.package.top < result.package.bottom <= 920


def test_an_empty_table_has_no_region(settings):
    result = detect_package(np.full((600, 800, 3), 140, np.uint8), settings())
    assert result.package is None
    assert not result.yolo_detected


def test_padding_stays_inside_the_photo():
    assert Box(5, 5, 105, 105).padded(0.1, 110, 200) == Box(0, 0, 110, 115)
