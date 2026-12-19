"""Computer-drawn package photos. They stand in for real photos, which the repo does not have."""

from io import BytesIO

import cv2
import numpy as np
from PIL import Image

COLOURS = [(38, 92, 138), (150, 52, 60), (46, 110, 84), (236, 238, 240), (90, 70, 130)]


def package_photo(
    seed: int = 0,
    width: int = 1600,
    height: int = 1200,
    *,
    name: str = "Samplomol 500",
    subtitle: str = "Paracetamol Tablets",
    batch: str = "BATCH SMP2401A",
    dates: str = "MFG 03/2025  EXP 02/2028",
) -> np.ndarray:
    """An RGB photo of one box on a table, with uneven light and slight camera noise."""
    rng = np.random.default_rng(seed)
    table = np.array(rng.integers(95, 185, 3), dtype=np.float32)
    photo = np.full((height, width, 3), table, dtype=np.float32)

    box = COLOURS[seed % len(COLOURS)]
    ink = (25, 30, 35) if sum(box) > 600 else (245, 245, 240)
    left, top = int(width * rng.uniform(0.1, 0.2)), int(height * rng.uniform(0.15, 0.25))
    right, bottom = int(width * rng.uniform(0.8, 0.9)), int(height * rng.uniform(0.75, 0.85))
    cv2.rectangle(photo, (left, top), (right, bottom), box, -1)
    unit = width / 1600
    lines = [
        (name, 3.0, 7),
        (subtitle, 1.5, 3),
        (batch, 1.3, 3),
        (dates, 1.3, 3),
    ]
    y = top
    for line, scale, weight in lines:
        y += int(130 * unit)
        cv2.putText(
            photo,
            line,
            (left + int(50 * unit), y),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale * unit,
            ink,
            max(1, round(weight * unit)),
            cv2.LINE_AA,
        )
    light = np.linspace(rng.uniform(0.75, 0.95), rng.uniform(0.95, 1.1), width)[None, :, None]
    noise = rng.normal(0, rng.uniform(1.5, 4), photo.shape)
    return _clip(cv2.GaussianBlur(photo, (0, 0), 0.7) * light + noise)


def blurred(photo: np.ndarray, sigma: float = 6) -> np.ndarray:
    """Out of focus, then camera noise on top, as a real sensor would add it."""
    noise = np.random.default_rng(1).normal(0, 2, photo.shape)
    return _clip(cv2.GaussianBlur(photo, (0, 0), sigma).astype(np.float32) + noise)


def motion_blurred(photo: np.ndarray, length: int = 35) -> np.ndarray:
    kernel = np.zeros((length, length), np.float32)
    kernel[length // 2] = 1 / length
    return cv2.filter2D(photo, -1, kernel)


def noisy(photo: np.ndarray, amount: float = 12) -> np.ndarray:
    """Grain from a phone raising its sensitivity in poor light."""
    return _clip(photo + np.random.default_rng(3).normal(0, amount, photo.shape))


def darkened(photo: np.ndarray, factor: float = 0.15) -> np.ndarray:
    return _clip(photo * factor)


def washed_out(photo: np.ndarray) -> np.ndarray:
    return _clip(photo * 0.1 + 228)


def with_glare(photo: np.ndarray, radius: float = 0.22) -> np.ndarray:
    """A bright reflection in the middle of the box, fading out at its edge."""
    height, width = photo.shape[:2]
    ys, xs = np.mgrid[:height, :width]
    distance = np.hypot(xs - width / 2, ys - height / 2) / (radius * height)
    return _clip(photo + (np.clip(1.8 - distance, 0, 1) * 260)[:, :, None])


def to_bytes(photo: np.ndarray, image_format: str = "JPEG", **options) -> bytes:
    buffer = BytesIO()
    Image.fromarray(photo).save(buffer, image_format, **options)
    return buffer.getvalue()


def _clip(values: np.ndarray) -> np.ndarray:
    return np.clip(values, 0, 255).astype(np.uint8)
