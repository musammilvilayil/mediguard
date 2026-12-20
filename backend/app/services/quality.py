"""Scores how well a photo can be read, from 0 to 100, and says what is wrong with it.

Only a photo that nothing can be read from is refused. Other problems lower the score and are
listed, and the text reader then shows whether they mattered. Every limit is a setting.
"""

from dataclasses import asdict, dataclass
from typing import Literal

import cv2
import numpy as np

from app.config import Settings

# The measures depend on the size, so larger photos are all measured at this one.
_MEASURE_SIDE = 1024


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
    score: int = 100
    coverage: float = 0.0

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

    gray = cv2.cvtColor(_shrink(pixels), cv2.COLOR_RGB2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness, contrast = float(gray.mean()), float(gray.std())
    glare_ratio = float((gray >= 250).mean())

    score, issues = _judge(
        min(width, height), sharpness, brightness, contrast, glare_ratio, settings
    )
    return QualityReport(
        width=width,
        height=height,
        sharpness=round(sharpness, 1),
        brightness=round(brightness, 1),
        contrast=round(contrast, 1),
        glare_ratio=round(glare_ratio, 4),
        issues=tuple(issues),
        score=score,
        coverage=round(_coverage(gray), 3),
    )


def _judge(
    side: int,
    sharpness: float,
    brightness: float,
    contrast: float,
    glare_ratio: float,
    settings: Settings,
) -> tuple[int, list[QualityIssue]]:
    """(score, issues). Each problem costs points."""
    score, issues = 100, []

    def found(points: int, code: str, message: str, tip: str, *, unusable: bool = False) -> None:
        nonlocal score
        score -= points
        issues.append(QualityIssue(code, "blocking" if unusable else "warning", message, tip))

    if side < settings.quality_low_side:
        found(
            35,
            "low_resolution",
            "The photo is very small, so fine print cannot be read.",
            "Move closer, or use the camera's normal photo size.",
            unusable=side < settings.quality_min_side,
        )
    if sharpness < settings.quality_blurry:
        found(
            30,
            "blurry",
            "The photo looks blurry. Fine print and batch codes may be misread.",
            "Hold the phone still, tap the package to focus, and take the photo again.",
        )
    elif sharpness < settings.quality_soft:
        found(
            10,
            "slightly_blurry",
            "The photo is slightly blurry. Small print may be misread.",
            "Hold the phone still and tap the package to focus.",
        )
    if brightness < settings.quality_dark:
        found(
            20,
            "too_dark",
            "The photo is too dark.",
            "Turn on a light or move to a window, and take the photo again.",
        )
    elif brightness > settings.quality_bright:
        found(
            20,
            "too_bright",
            "The photo is too bright.",
            "Turn off the flash, or move out of direct light, and take the photo again.",
        )
    if glare_ratio > settings.quality_glare:
        found(
            15,
            "glare",
            "Large parts of the photo are pure white, so print under a reflection is lost.",
            "Tilt the package a little, or turn off the flash.",
        )
    if contrast < settings.quality_low_contrast:
        found(
            15,
            "low_contrast",
            "The print hardly stands out from the package.",
            "Use more even light, and put the package on a plain surface.",
            unusable=contrast < settings.quality_min_contrast,
        )
    return max(0, score), issues


def _shrink(pixels: np.ndarray) -> np.ndarray:
    scale = _MEASURE_SIDE / max(pixels.shape[:2])
    if scale >= 1:
        return pixels
    return cv2.resize(pixels, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)


def _coverage(gray: np.ndarray) -> float:
    """Share of the photo inside the box around its largest outline, usually the package."""
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 40, 120)
    joined = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    outlines, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = (cv2.boundingRect(outline) for outline in outlines)
    return max((w * h for _, _, w, h in boxes), default=0) / gray.size
