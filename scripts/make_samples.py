"""Draws the sample photos into datasets/medicine_images, and for the website into
frontend/public/samples.

The "-wide" versions show the same boxes with room for words beside them, for the first page.

The products are made up and match the sample reference data. Nothing here is a real medicine.
"""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "frontend" / "public" / "samples"
FOLDER = ROOT / "datasets" / "medicine_images"
SIZE = (1600, 1200)
WIDE, WIDE_SHIFT = (2400, 1100), (880, -50)
FRONT = (1080, 560)
BLUE, RED, GREEN, PLUM = (24, 78, 140), (150, 36, 40), (20, 98, 84), (118, 34, 66)
SAMPLOMOL = {
    "name": "Samplomol 500",
    "what": "Paracetamol Tablets IP 500 mg",
    "print": ("Batch No. SMP2401A", "MFG 03/2025", "EXP 02/2028"),
    "maker": "SAMPLE Northfield Labs",
    "colour": BLUE,
    "second": (232, 92, 48),
}


def _changed(box: dict, **changes) -> dict:
    return {**box, **changes}


def _print(batch: str, made: str, expires: str) -> tuple[str, str, str]:
    return f"Batch No. {batch}", f"MFG {made}", f"EXP {expires}"


BOXES = {
    "matches-records": SAMPLOMOL,
    "wrong-expiry-date": _changed(SAMPLOMOL, print=_print("SMP2401A", "03/2025", "02/2030")),
    "unknown-batch": {
        "name": "Mockazole 20",
        "what": "Omeprazole Capsules IP 20 mg",
        "print": _print("MKZ7790", "04/2026", "03/2028"),
        "maker": "SAMPLE Riverbend Pharma",
        "colour": PLUM,
        "second": (240, 170, 40),
    },
    "wrong-batch": {
        "name": "Demoxil 500",
        "what": "Amoxicillin Capsules IP 500 mg",
        "print": _print("TRF7701", "02/2025", "01/2028"),
        "maker": "SAMPLE Northfield Labs",
        "colour": GREEN,
        "second": (244, 190, 60),
    },
    "expired": _changed(SAMPLOMOL, print=_print("SMP2100X", "02/2021", "01/2024")),
    "misspelled-brand": _changed(
        SAMPLOMOL, name="Samplumol 500", print=_print("SMP2402B", "09/2025", "08/2028")
    ),
    "other-batch-in-qr": {
        "name": "Testifen 400",
        "what": "Ibuprofen Tablets IP 400 mg",
        "print": _print("TF40018", "11/2025", "10/2028"),
        "maker": "SAMPLE Riverbend Pharma",
        "colour": RED,
        "second": (70, 90, 120),
        "qr": "TF40099",
    },
}
ON_THE_FIRST_PAGE = ("matches-records", "wrong-expiry-date", "unknown-batch")


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size)  # comes with Pillow, so the result is the same everywhere


def _qr(payload: str, side: int) -> Image.Image:
    code = cv2.QRCodeEncoder.create().encode(payload)
    return Image.fromarray(code).resize((side, side), Image.Resampling.NEAREST).convert("RGB")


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
    draw.text((50, 278), "Sample pack for testing.", font=_font(32), fill=(70, 78, 88))
    draw.text((50, 320), "Not a medicine.", font=_font(32), fill=(70, 78, 88))
    batch = box["print"][0].removeprefix("Batch No. ")
    face.paste(_qr(f"https://sample.example/p?batch={box.get('qr', batch)}", 132), (46, 370))
    draw.text((50, 512), f"Mfg. by {box['maker']}", font=_font(30), fill=(40, 46, 54))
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
    for folder in (TARGET, FOLDER):
        folder.mkdir(parents=True, exist_ok=True)
    photos = {name: _photo(box) for name, box in BOXES.items()}
    soft = cv2.GaussianBlur(photos["matches-records"], (0, 0), 9).astype(np.float32)
    noise = np.random.default_rng(1).normal(0, 2, soft.shape)
    photos["blurry"] = np.clip(soft + noise, 0, 255).astype(np.uint8)
    for name, photo in photos.items():
        image = Image.fromarray(photo)
        for folder in (TARGET, FOLDER):
            image.save(folder / f"{name}.jpg", quality=86, optimize=True)
        # The box fills the small version, which is shown on a button.
        small = image.crop((180, 180, 1440, 936)).resize((400, 240), Image.Resampling.LANCZOS)
        small.save(TARGET / f"{name}-small.jpg", quality=82, optimize=True)
        print(f"Saved {name}.jpg")
    for name in ON_THE_FIRST_PAGE:
        wide = Image.fromarray(_photo(BOXES[name], WIDE, WIDE_SHIFT))
        wide.save(TARGET / f"{name}-wide.webp", quality=80, method=6)
        print(f"Saved {name}-wide.webp")


if __name__ == "__main__":
    main()
