"""Checks whether a photo is clear enough to read. Limits come from the settings."""

from dataclasses import asdict, dataclass
from typing import Literal

import cv2
import numpy as np

from app.config import Settings

# Sharpness depends on image size, so larger photos are all measured at this size.
_MEASURE_SIDE = 1024
_GRID = 16
_SHARPEST_TILES = 8
_MIN_TILE_VARIANCE = 50.0


@dataclass(frozen=True)
class QualityIssue:
    code: str
    # "blocking": the photo cannot be used. "warning": it is used, but part may be unreadable.
    severity: Literal["blocking", "warning"]
    message: str
    tip: str


@dataclass(frozen=True)
class QualityReport:
    width: int
    height: int
    sharpness: float
    brightness: float
    contrast: float
    glare_ratio: float
    issues: tuple[QualityIssue, ...]

    @property
    def usable(self) -> bool:
        return not any(issue.severity == "blocking" for issue in self.issues)

    def to_dict(self) -> dict:
        return {"usable": self.usable, **asdict(self), "issues": [asdict(i) for i in self.issues]}


def assess_quality(
    pixels: np.ndarray, settings: Settings, original_size: tuple[int, int] | None = None
) -> QualityReport:
    """`pixels` is RGB. `original_size` is (width, height) before any shrinking."""
    height, width = pixels.shape[:2]
    if original_size:
        width, height = original_size

    small = _shrink(pixels)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    sharpness = _sharpness(gray)
    brightness = float(gray.mean())
    contrast = float(gray.std())
    glare_ratio = _glare_ratio(small)

    issues = []
    if min(width, height) < settings.quality_min_short_side:
        issues.append(
            QualityIssue(
                "low_resolution",
                "blocking",
                "The photo is too small to read the print.",
                "Use your camera's normal photo size and fill the frame with the package.",
            )
        )
    if brightness < settings.quality_min_brightness:
        issues.append(
            QualityIssue(
                "too_dark",
                "blocking",
                "The photo is too dark.",
                "Move to a brighter place or turn on a light.",
            )
        )
    # A white box is bright too, but its print gives contrast. A washed-out photo has none.
    if brightness > settings.quality_max_brightness and contrast < settings.quality_min_contrast:
        issues.append(
            QualityIssue(
                "too_bright",
                "blocking",
                "The photo is washed out.",
                "Move out of direct light, or turn off the flash.",
            )
        )
    if sharpness < settings.quality_min_sharpness:
        issues.append(
            QualityIssue(
                "blurry",
                "blocking",
                "The photo is blurry.",
                "Hold the phone still, tap the package to focus, and take the photo again.",
            )
        )
    if glare_ratio > settings.quality_max_glare_ratio:
        issues.append(
            QualityIssue(
                "glare",
                "warning",
                "Part of the package may be hidden by a bright reflection.",
                "Tilt the package slightly or turn off the flash.",
            )
        )
    return QualityReport(
        width=width,
        height=height,
        sharpness=round(sharpness, 3),
        brightness=round(brightness, 1),
        contrast=round(contrast, 1),
        glare_ratio=round(glare_ratio, 4),
        issues=tuple(issues),
    )


def _shrink(pixels: np.ndarray) -> np.ndarray:
    height, width = pixels.shape[:2]
    scale = _MEASURE_SIDE / max(height, width)
    if scale >= 1:
        return pixels
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return cv2.resize(pixels, size, interpolation=cv2.INTER_AREA)


def _sharpness(gray: np.ndarray) -> float:
    """Variance of the Laplacian, divided by the local contrast, where there is print.

    The plain variance also falls when a photo is dim or the package is small in the frame,
    so it refused sharp photos. Dividing by contrast removes the effect of light. Looking only
    at the most detailed parts removes the effect of empty background. The light blur and the
    contrast floor stop camera noise from counting as detail.
    """
    smooth = cv2.GaussianBlur(gray.astype(np.float32), (3, 3), 0)
    contrast = _tile_variances(smooth)
    edges = _tile_variances(cv2.Laplacian(smooth, cv2.CV_32F))
    textured = contrast >= max(_MIN_TILE_VARIANCE, 0.1 * contrast.max())
    if not textured.any():
        return 0.0
    edges, contrast = edges[textured], contrast[textured]
    sharpest = np.argsort(edges)[-_SHARPEST_TILES:]
    return float(np.median(edges[sharpest] / contrast[sharpest]))


def _tile_variances(values: np.ndarray) -> np.ndarray:
    rows = np.array_split(values, _GRID)
    return np.array([tile.var() for row in rows for tile in np.array_split(row, _GRID, axis=1)])


def _glare_ratio(pixels: np.ndarray) -> float:
    """Share of the photo covered by its largest pure-white patch.

    Patches touching the edge are ignored: those are usually a white table or background.
    """
    white = (pixels.min(axis=2) >= 250).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(white, connectivity=8)
    height, width = white.shape
    inside = (
        (stats[:, cv2.CC_STAT_LEFT] > 0)
        & (stats[:, cv2.CC_STAT_TOP] > 0)
        & (stats[:, cv2.CC_STAT_LEFT] + stats[:, cv2.CC_STAT_WIDTH] < width)
        & (stats[:, cv2.CC_STAT_TOP] + stats[:, cv2.CC_STAT_HEIGHT] < height)
    )
    inside[0] = False  # component 0 is everything that is not white
    return float(stats[inside, cv2.CC_STAT_AREA].max(initial=0) / white.size)
