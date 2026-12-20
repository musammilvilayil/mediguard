from functools import lru_cache

import numpy as np
import pytest
import sample_images as s
from app.config import Settings
from app.services.quality import QualityReport, _judge, assess_quality

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)


@lru_cache
def _photo(seed: int) -> np.ndarray:
    return s.package_photo(seed)


def _codes(report: QualityReport, severity: str | None = None) -> set[str]:
    return {i.code for i in report.issues if severity in (None, i.severity)}


@pytest.mark.parametrize("seed", range(5))
def test_a_clear_photo_passes_whatever_the_box_colour(seed):
    report = assess_quality(_photo(seed), SETTINGS)
    assert report.usable
    assert report.issues == ()


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda p: s.darkened(p, 0.4), id="dim room"),
        pytest.param(s.noisy, id="grainy"),
        pytest.param(lambda p: s.blurred(p, 1.5), id="slightly soft"),
        pytest.param(lambda p: np.pad(p, ((600, 600), (800, 800), (0, 0)), "edge"), id="far away"),
    ],
)
def test_imperfect_but_readable_photos_are_not_refused(change):
    assert assess_quality(change(_photo(0)), SETTINGS).usable


# --- The rules of the addendum (X2) -----------------------------------------------------
# They replaced stricter ones, which refused blurry, dark and washed-out photos. Now only a
# photo that nothing can be read from is refused, and everything else costs points.


def _judged(side=1000, sharpness=100.0, brightness=120.0, contrast=40.0, glare=0.0):
    score, issues = _judge(side, sharpness, brightness, contrast, glare, SETTINGS)
    return score, [issue.code for issue in issues]


@pytest.mark.parametrize(
    ("values", "score", "codes"),
    [
        ({}, 100, []),
        ({"side": 180}, 100, []),
        ({"side": 179}, 65, ["low_resolution"]),
        ({"sharpness": 60}, 100, []),
        ({"sharpness": 59.9}, 90, ["slightly_blurry"]),
        ({"sharpness": 25}, 90, ["slightly_blurry"]),
        ({"sharpness": 24.9}, 70, ["blurry"]),
        ({"brightness": 45}, 100, []),
        ({"brightness": 44.9}, 80, ["too_dark"]),
        ({"brightness": 235}, 100, []),
        ({"brightness": 235.1}, 80, ["too_bright"]),
        ({"glare": 0.28}, 100, []),
        ({"glare": 0.29}, 85, ["glare"]),
        ({"contrast": 18}, 100, []),
        ({"contrast": 17.9}, 85, ["low_contrast"]),
        ({"sharpness": 1, "brightness": 10}, 50, ["blurry", "too_dark"]),
        (
            {"side": 100, "sharpness": 1, "brightness": 10, "glare": 0.5, "contrast": 5},
            0,
            ["low_resolution", "blurry", "too_dark", "glare", "low_contrast"],
        ),
    ],
)
def test_every_limit_costs_its_points(values, score, codes):
    assert _judged(**values) == (score, codes)


@pytest.mark.parametrize(
    ("side", "contrast", "usable"), [(120, 8, True), (119, 40, False), (1000, 7.9, False)]
)
def test_only_tiny_or_flat_photos_are_refused(side, contrast, usable):
    _, issues = _judge(side, 100, 120, contrast, 0, SETTINGS)
    assert all(issue.severity != "blocking" for issue in issues) is usable


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param(s.blurred, "blurry", id="out of focus"),
        pytest.param(s.motion_blurred, "blurry", id="moved"),
        pytest.param(lambda p: s.blurred(p, 1.5), "slightly_blurry", id="slightly soft"),
        pytest.param(s.darkened, "too_dark", id="dark"),
        pytest.param(s.washed_out, "too_bright", id="washed out"),
        pytest.param(lambda p: p[::7, ::7], "low_resolution", id="tiny"),
        pytest.param(lambda p: s.noisy(np.full_like(p, 140)), "low_contrast", id="nothing in view"),
    ],
)
def test_bad_photos_get_a_specific_message_and_a_tip(change, code):
    report = assess_quality(change(_photo(1)), SETTINGS)
    assert code in _codes(report)
    assert report.score < 100
    assert all(issue.message and issue.tip for issue in report.issues)


def test_glare_counts_pure_white():
    white = _photo(0).copy()
    white[:, : white.shape[1] // 2] = 255
    assert "glare" in _codes(assess_quality(white, SETTINGS), "warning")


def test_coverage_is_the_share_of_the_package():
    full = assess_quality(_photo(0), SETTINGS).coverage
    far = assess_quality(
        np.pad(_photo(0), ((600, 600), (800, 800), (0, 0)), "edge"), SETTINGS
    ).coverage
    assert 0.2 < full < 0.8
    assert far < full / 2


def test_resolution_uses_the_size_before_shrinking():
    small = _photo(0)[::7, ::7]
    assert "low_resolution" in _codes(assess_quality(small, SETTINGS))
    report = assess_quality(small, SETTINGS, original_size=(1600, 1200))
    assert "low_resolution" not in _codes(report)
    assert (report.width, report.height) == (1600, 1200)


def test_limits_come_from_the_settings():
    strict = Settings(_env_file=None, jwt_secret="x" * 32, quality_blurry=9999)
    assert _codes(assess_quality(_photo(0), strict)) == {"blurry"}


@pytest.mark.parametrize("value", [0, 255])
def test_a_plain_image_does_not_crash(value):
    assert not assess_quality(np.full((500, 500, 3), value, np.uint8), SETTINGS).usable
