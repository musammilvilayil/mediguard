"""Finds the medicine package in a photo.

Three levels, best first:
1. custom      YOLOv8 weights trained on medicine packages (YOLO_WEIGHTS). None exist yet.
2. generic     the public YOLOv8n weights. They know 80 everyday objects, none of them a
               medicine box, so they can point at a box-like object but prove nothing.
3. opencv      the largest area with print-like detail. No learning involved.

Only level 1 can say "there is no package here". With the others, the whole photo is read.
"""

import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import cv2
import numpy as np

from app.config import Settings

logger = logging.getLogger("mediguard")
os.environ.setdefault("YOLO_AUTOINSTALL", "false")  # never install packages while running
os.environ.setdefault("YOLO_OFFLINE", "true")  # no usage reports and no downloads

# Everyday objects that a medicine box, bottle or strip is commonly mistaken for.
_BOX_LIKE = {"book", "bottle", "cell phone", "remote", "suitcase", "handbag", "toothbrush", "cup"}

Method = Literal["custom", "generic", "opencv"]


@dataclass(frozen=True)
class Box:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def area(self) -> int:
        return max(0, self.right - self.left) * max(0, self.bottom - self.top)

    def padded(self, share: float, width: int, height: int) -> "Box":
        dx, dy = (
            round((self.right - self.left) * share),
            round((self.bottom - self.top) * share),
        )
        return Box(
            max(0, self.left - dx),
            max(0, self.top - dy),
            min(width, self.right + dx),
            min(height, self.bottom + dy),
        )

    def crop(self, pixels: np.ndarray) -> np.ndarray:
        return pixels[self.top : self.bottom, self.left : self.right]


@dataclass(frozen=True)
class DetectionResult:
    method: Method
    package: Box | None
    confidence: float | None = None
    label: str | None = None

    @property
    def yolo_detected(self) -> bool:
        """True only when YOLO itself found the object."""
        return self.method != "opencv" and self.package is not None

    @property
    def rules_out_a_package(self) -> bool:
        return self.method == "custom" and self.package is None


@lru_cache(maxsize=4)
def _load_yolo(path: str):
    from ultralytics import YOLO

    return YOLO(path)


def available_method(settings: Settings) -> Method:
    if _exists(settings.yolo_weights):
        return "custom"
    return "generic" if _exists(settings.yolo_generic_weights) else "opencv"


def detect_package(pixels: np.ndarray, settings: Settings) -> DetectionResult:
    method = available_method(settings)
    try:
        if method == "custom":
            found = _run_yolo(pixels, settings.yolo_weights, settings)
            return DetectionResult("custom", *(found or (None, None, None)))
        if method == "generic":
            found = _run_yolo(pixels, settings.yolo_generic_weights, settings, only=_BOX_LIKE)
            if found:
                return DetectionResult("generic", *found)
    except ImportError:
        logger.warning("Weights are present, but ultralytics is not installed.")
    logger.info("No trained package detector; using simple region detection.")
    return DetectionResult("opencv", _print_region(pixels))


def _exists(path: Path | None) -> bool:
    return path is not None and path.is_file()


def _run_yolo(
    pixels: np.ndarray, weights: Path, settings: Settings, only: set[str] | None = None
) -> tuple[Box, float, str] | None:
    """The most confident detection, larger ones first when equally sure."""
    # Ultralytics expects BGR arrays, as OpenCV loads them.
    result = _load_yolo(str(weights)).predict(
        pixels[:, :, ::-1],
        conf=settings.yolo_min_confidence,
        imgsz=640,
        device="cpu",
        verbose=False,
    )[0]
    found = []
    for (left, top, right, bottom), confidence, kind in zip(
        result.boxes.xyxy.tolist(),
        result.boxes.conf.tolist(),
        result.boxes.cls.tolist(),
        strict=True,
    ):
        label = result.names[int(kind)]
        if only is None or label in only:
            found.append((Box(int(left), int(top), int(right), int(bottom)), confidence, label))
    return max(found, key=lambda item: (round(item[1], 1), item[0].area), default=None)


def _print_region(pixels: np.ndarray) -> Box | None:
    """Joins nearby strong edges, which print has many of, and returns the largest group."""
    height, width = pixels.shape[:2]
    scale = min(1.0, 800 / max(height, width))
    small = cv2.resize(pixels, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_RGB2GRAY), (3, 3), 0)
    gradient = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    if gradient.max() < 20:
        return None
    _, edges = cv2.threshold(gradient, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    joined = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    contours, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    left, top, w, h = cv2.boundingRect(max(contours, key=cv2.contourArea))
    if w * h < 0.02 * small.shape[0] * small.shape[1]:
        return None
    return Box(*(round(value / scale) for value in (left, top, left + w, top + h)))
