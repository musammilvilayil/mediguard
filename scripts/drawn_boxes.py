"""Draws random medicine boxes whose print is known exactly, to measure the app with.

Every name is made up from syllables. Drawn photos are easier than real ones: one clean font, no
folds, no foil and no dotted ink. Results on them show what the app can do at best.
"""

from dataclasses import dataclass, replace
from datetime import date

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FRONT = (1080, 560)
STARTS = ["Bel", "Cor", "Dax", "Fen", "Gly", "Hap", "Jov", "Kel", "Lum", "Mor", "Nex", "Pra"]
MIDDLES = ["a", "i", "o", "ora", "eli", "umi", "ado", "ine", "ova", "iza"]
ENDS = ["dril", "fen", "max", "mol", "pril", "quin", "tab", "vir", "xin", "zole"]
STRENGTHS = [5, 10, 20, 40, 50, 100, 250, 400, 500, 650]
FORMS = ["Tablets IP", "Capsules IP", "Film Coated Tablets", "Oral Tablets"]
BATCH_LABELS = ["Batch No. {}", "B.No. {}", "B. NO.: {}", "BATCH: {}", "LOT {}"]
MFG_LABELS = ["MFG {}", "MFD. {}", "Mfg. Date: {}", "MFG.DT. {}"]
EXP_LABELS = ["EXP {}", "EXP. {}", "Exp. Date: {}", "EXPIRY {}"]
DATES = ["%m/%Y", "%b %Y", "%b.%Y", "%m/%y", "%b-%y"]


@dataclass(frozen=True)
class Box:
    name: str
    batch: str
    made: date
    expires: date


@dataclass(frozen=True)
class Photo:
    pixels: np.ndarray
    lines: tuple[str, ...]  # exactly what is printed


def random_box(rng: np.random.Generator) -> Box:
    name = "".join(str(rng.choice(part)) for part in (STARTS, MIDDLES, ENDS))
    letters = "".join(rng.choice(list("ABCDEFGHJKLMNPRSTUVWXYZ"), int(rng.integers(2, 4))))
    batch = f"{letters}{rng.integers(1000, 99999)}{rng.choice(['', '', 'A', 'B'])}"
    made = add_months(date(2025, 1, 1), int(rng.integers(0, 20)))
    return Box(
        f"{name} {rng.choice(STRENGTHS)}", batch, made, add_months(made, int(rng.choice([24, 36])))
    )


def add_months(day: date, months: int) -> date:
    years, month = divmod(day.month - 1 + months, 12)
    return day.replace(year=day.year + years, month=month + 1)


def draw(box: Box, rng: np.random.Generator, *, hard: bool = False, short_side=1200) -> Photo:
    """`hard`: smaller in the frame, more tilted, dimmer, softer, and with fainter print."""
    face, lines = _front(box, rng, hard)
    width, height = 1600, 1200
    table = rng.integers(60, 215, 3).astype(np.float32)
    photo = np.full((height, width, 3), table, np.float32)
    photo += cv2.GaussianBlur(rng.normal(0, 60, photo.shape).astype(np.float32), (0, 0), 25)

    w, h = FRONT
    flat = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    size = rng.uniform(0.75, 1.0) if hard else rng.uniform(1.0, 1.25)
    turn = np.radians(rng.uniform(-14, 14) if hard else rng.uniform(-6, 6))
    spin = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
    corners = (flat - [w / 2, h / 2]) * size @ spin.T + [width / 2, height / 2]
    corners += rng.uniform(-1, 1, (4, 2)) * (45 if hard else 20)
    move = cv2.getPerspectiveTransform(flat, corners.astype(np.float32))
    warped = cv2.warpPerspective(face.astype(np.float32), move, (width, height))
    mask = cv2.warpPerspective(np.ones((h, w), np.float32), move, (width, height))[:, :, None]
    photo = photo * (1 - mask) + warped * mask

    side = np.linspace(rng.uniform(0.7, 0.95), rng.uniform(0.95, 1.1), width)[None, :, None]
    photo *= side * (rng.uniform(0.45, 0.8) if hard else rng.uniform(0.85, 1.05))
    if short_side != height:
        scale = short_side / height
        photo = cv2.resize(photo, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    photo = cv2.GaussianBlur(photo, (0, 0), rng.uniform(1.0, 1.7) if hard else 0.7)
    photo += rng.normal(0, rng.uniform(4, 8) if hard else 2, photo.shape)
    return Photo(np.clip(photo, 0, 255).astype(np.uint8), lines)


def empty_table(rng: np.random.Generator) -> np.ndarray:
    blank = draw(random_box(rng), rng).pixels
    photo = np.full(blank.shape, rng.integers(60, 215, 3), np.float32)
    photo += cv2.GaussianBlur(rng.normal(0, 90, photo.shape).astype(np.float32), (0, 0), 3)
    return np.clip(photo, 0, 255).astype(np.uint8)


def with_dates(box: Box, *, made: int = 0, expires: int = 0) -> Box:
    return replace(box, made=add_months(box.made, made), expires=add_months(box.expires, expires))


def _front(box: Box, rng: np.random.Generator, hard: bool) -> tuple[np.ndarray, tuple[str, ...]]:
    width = FRONT[0]
    face = Image.new("RGB", FRONT, (248, 248, 246))
    pen = ImageDraw.Draw(face)
    band = tuple(int(v) for v in rng.integers(15, 130, 3))
    pen.rectangle((0, 0, width, 250), fill=band)
    style = str(rng.choice(DATES))
    name, what = box.name, f"{rng.choice(FORMS)} {box.name.split()[-1]} mg"
    strip = [
        str(rng.choice(BATCH_LABELS)).format(box.batch),
        str(rng.choice(MFG_LABELS)).format(box.made.strftime(style).upper()),
        str(rng.choice(EXP_LABELS)).format(box.expires.strftime(style).upper()),
    ]
    grey = int(rng.integers(90, 140) if hard else rng.integers(15, 60))
    size = int(rng.integers(30, 40) if hard else rng.integers(40, 54))
    pen.text((48, 52), name, font=ImageFont.load_default(int(rng.integers(84, 108))), fill="white")
    pen.text((50, 182), what, font=ImageFont.load_default(38), fill="white")
    for index, line in enumerate(strip):
        font = ImageFont.load_default(size)
        # Long lines start further left, so that nothing is printed past the edge of the box.
        left = min(int(rng.integers(480, 560)), int(width - 30 - pen.textlength(line, font)))
        pen.text((left, 300 + index * 74), line, font=font, fill=(grey,) * 3)
    return np.asarray(face), (name, what, *strip)
