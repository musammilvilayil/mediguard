"""Draws the sample photos the website offers, in frontend/public/samples.

The "-wide" versions show the same boxes with room for words beside them, for the first page.

The products are made up and match the sample reference data. Nothing here is a real medicine.
"""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TARGET = Path(__file__).resolve().parents[1] / "frontend" / "public" / "samples"
SIZE = (1600, 1200)
WIDE, WIDE_SHIFT = (2400, 1100), (880, -50)
FRONT = (1080, 560)

BOXES = {
    "matches-records": {
        "name": "Samplomol 500",
        "what": "Paracetamol Tablets IP 500 mg",
        "print": ("Batch No. SMP2401A", "MFG 03/2025", "EXP 02/2028"),
        "colour": (24, 78, 140),
        "second": (232, 92, 48),
    },
    "wrong-expiry-date": {
        "name": "Samplomol 500",
        "what": "Paracetamol Tablets IP 500 mg",
        "print": ("Batch No. SMP2401A", "MFG 03/2025", "EXP 02/2030"),
        "colour": (24, 78, 140),
        "second": (232, 92, 48),
    },
    "unknown-batch": {
        "name": "Mockazole 20",
        "what": "Omeprazole Capsules IP 20 mg",
        "print": ("Batch No. MKZ7790", "MFG 04/2026", "EXP 03/2028"),
        "colour": (118, 34, 66),
        "second": (240, 170, 40),
    },
}


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size)  # comes with Pillow, so the result is the same everywhere


def _front(box: dict) -> np.ndarray:
    width = FRONT[0]
    face = Image.new("RGB", FRONT, (250, 250, 248))
    draw = ImageDraw.Draw(face)
    draw.rectangle((0, 0, width, 250), fill=box["colour"])
    draw.polygon(
        [(width - 330, 0), (width, 0), (width, 250), (width - 190, 250)], fill=box["second"]
    )
    draw.text((48, 52), box["name"], font=_font(104), fill="white")
    draw.text((50, 182), box["what"], font=_font(38), fill="white")
    draw.text((50, 290), "Sample pack for testing.", font=_font(32), fill=(70, 78, 88))
    draw.text((50, 336), "Not a medicine.", font=_font(32), fill=(70, 78, 88))
    for index, line in enumerate(box["print"]):
        draw.text((560, 300 + index * 74), line, font=_font(50), fill=(22, 24, 28))
    return np.asarray(face)


def _photo(box: dict, size: tuple[int, int] = SIZE, shift: tuple[int, int] = (0, 0)) -> np.ndarray:
    """The box lying on a table, seen at a slight angle, in soft light from the left."""
    rng = np.random.default_rng(7)
    width, height = size
    xs = np.linspace(0, 1, width, dtype=np.float32)[None, :, None]
    ys = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    table = np.array((198, 190, 178), np.float32) * (1.04 - 0.12 * xs - 0.06 * ys)
    grain = cv2.GaussianBlur(
        rng.normal(0, 1, (height, width)).astype(np.float32), (0, 0), 40, sigmaY=1
    )
    photo = table + grain[:, :, None] * 60

    corners = np.array([[238, 292], [1352, 250], [1386, 838], [262, 886]], np.float32)
    corners += np.array(shift, np.float32)
    depth = np.array([[14, 62]], np.float32)

    shadow = np.zeros((height, width), np.float32)
    cv2.fillConvexPoly(shadow, (corners + np.array([46, 78])).astype(np.int32), 1)
    photo *= 1 - 0.42 * cv2.GaussianBlur(shadow, (0, 0), 30)[:, :, None]

    edge = np.concatenate([corners[[3, 2]], corners[[2, 3]] + depth]).astype(np.int32)
    cv2.fillConvexPoly(photo, edge, tuple(float(c) * 0.62 for c in box["colour"]), cv2.LINE_AA)

    w, h = FRONT
    flat = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    move = cv2.getPerspectiveTransform(flat, corners)
    face = cv2.warpPerspective(_front(box), move, size, flags=cv2.INTER_AREA).astype(np.float32)
    mask = cv2.warpPerspective(np.ones((h, w), np.float32), move, size)[:, :, None]
    photo = photo * (1 - mask) + face * (1.0 - 0.10 * xs) * mask
    photo = cv2.GaussianBlur(photo, (0, 0), 0.8) + rng.normal(0, 2.2, photo.shape)
    return np.clip(photo, 0, 255).astype(np.uint8)


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    photos = {name: _photo(box) for name, box in BOXES.items()}
    soft = cv2.GaussianBlur(photos["matches-records"], (0, 0), 9).astype(np.float32)
    noise = np.random.default_rng(1).normal(0, 2, soft.shape)
    photos["blurry"] = np.clip(soft + noise, 0, 255).astype(np.uint8)
    for name, photo in photos.items():
        image = Image.fromarray(photo)
        image.save(TARGET / f"{name}.jpg", quality=86, optimize=True)
        # The box fills the small version, which is shown on a button.
        small = image.crop((180, 180, 1440, 936)).resize((400, 240), Image.Resampling.LANCZOS)
        small.save(TARGET / f"{name}-small.jpg", quality=82, optimize=True)
        print(f"Saved {name}.jpg")
    for name, box in BOXES.items():
        wide = Image.fromarray(_photo(box, WIDE, WIDE_SHIFT))
        wide.save(TARGET / f"{name}-wide.webp", quality=80, method=6)
        print(f"Saved {name}-wide.webp")


if __name__ == "__main__":
    main()
