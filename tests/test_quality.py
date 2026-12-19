from functools import lru_cache

import numpy as np
import pytest
import sample_images as s
from app.config import Settings
from app.services.quality import QualityReport, assess_quality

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


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param(s.blurred, "blurry", id="out of focus"),
        pytest.param(s.motion_blurred, "blurry", id="moved"),
        pytest.param(lambda p: s.noisy(s.blurred(p)), "blurry", id="out of focus and grainy"),
        pytest.param(s.darkened, "too_dark", id="dark"),
        pytest.param(s.washed_out, "too_bright", id="washed out"),
        pytest.param(lambda p: p[::4, ::4], "low_resolution", id="tiny"),
        pytest.param(lambda p: s.noisy(np.full_like(p, 140)), "blurry", id="nothing in view"),
    ],
)
def test_unusable_photos_are_refused_with_a_tip(change, code):
    report = assess_quality(change(_photo(1)), SETTINGS)
    assert not report.usable
    assert code in _codes(report, "blocking")
    assert all(issue.message and issue.tip for issue in report.issues)


def test_glare_is_a_warning_and_a_white_background_is_not_glare():
    assert "glare" in _codes(assess_quality(s.with_glare(_photo(0)), SETTINGS), "warning")
    on_white = np.full((1600, 2000, 3), 255, np.uint8)
    on_white[200:1400, 200:1800] = _photo(0)
    assert "glare" not in _codes(assess_quality(on_white, SETTINGS))


def test_resolution_uses_the_size_before_shrinking():
    small = _photo(0)[::3, ::3]
    assert "low_resolution" in _codes(assess_quality(small, SETTINGS))
    report = assess_quality(small, SETTINGS, original_size=(1600, 1200))
    assert "low_resolution" not in _codes(report)
    assert (report.width, report.height) == (1600, 1200)


def test_limits_come_from_the_settings():
    strict = Settings(_env_file=None, jwt_secret="x" * 32, quality_min_sharpness=99)
    assert _codes(assess_quality(_photo(0), strict)) == {"blurry"}


@pytest.mark.parametrize("value", [0, 255])
def test_a_plain_image_does_not_crash(value):
    assert not assess_quality(np.full((500, 500, 3), value, np.uint8), SETTINGS).usable
