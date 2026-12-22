"""Reads the text on a photo. Which engine does it is chosen with OCR_ENGINE.

Each engine is one function that returns text lines, so another can be added without touching
the rules in parsing.py.
"""

import logging
from collections.abc import Callable
from dataclasses import replace
from functools import lru_cache

import cv2
import numpy as np

from app.config import Settings
from app.services.parsing import (
    DESCRIPTIONS,
    FIELDS,
    DateField,
    Field,
    OcrResult,
    Point,
    TextLine,
    normalize_batch,
    parse_date,
    parse_fields,
)

__all__ = [
    "DESCRIPTIONS",
    "DateField",
    "Field",
    "OcrResult",
    "TextLine",
    "normalize_batch",
    "parse_date",
    "parse_fields",
    "read_package",
    "read_photo",
    "read_stamp",
]

logger = logging.getLogger("mediguard")
# Letters in a smaller photo are too small for the reader, so it is enlarged first.
_SMALL_SIDE, _ENLARGED_SIDE = 600, 1200
# Stamped print is made of dots or wide thin strokes, which a smaller picture joins to letters.
_STAMP_SIDE = 800


# --- Engines -----------------------------------------------------------------


@lru_cache(maxsize=1)
def _rapidocr():
    import onnxruntime
    from rapidocr import RapidOCR

    # Photos are private, so the library may not report anything about how it is used.
    onnxruntime.disable_telemetry_events()
    return RapidOCR(params={"Global.log_level": "error"})


def _read_with_rapidocr(pixels: np.ndarray) -> list[TextLine]:
    result = _rapidocr()(pixels[:, :, ::-1])
    if result.boxes is None or result.txts is None:
        return []
    return [
        _line(text, score, box)
        for box, text, score in zip(result.boxes, result.txts, result.scores, strict=True)
    ]


@lru_cache(maxsize=1)
def _easyocr():
    import easyocr

    return easyocr.Reader(["en"], gpu=False, verbose=False)


def _read_with_easyocr(pixels: np.ndarray) -> list[TextLine]:
    return [_line(text, score, box) for box, text, score in _easyocr().readtext(pixels)]


def _read_with_tesseract(pixels: np.ndarray) -> list[TextLine]:
    import pytesseract

    data = pytesseract.image_to_data(pixels, output_type=pytesseract.Output.DICT)
    lines: dict[tuple, list[int]] = {}
    for i, text in enumerate(data["text"]):
        if text.strip() and float(data["conf"][i]) >= 0:
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            lines.setdefault(key, []).append(i)
    return [
        TextLine(
            text=" ".join(data["text"][i] for i in words),
            confidence=sum(float(data["conf"][i]) for i in words) / len(words) / 100,
            left=min(data["left"][i] for i in words),
            top=min(data["top"][i] for i in words),
            right=max(data["left"][i] + data["width"][i] for i in words),
            bottom=max(data["top"][i] + data["height"][i] for i in words),
        )
        for words in lines.values()
    ]


ENGINES: dict[str, Callable[[np.ndarray], list[TextLine]]] = {
    "rapidocr": _read_with_rapidocr,
    "easyocr": _read_with_easyocr,
    "tesseract": _read_with_tesseract,
}


def _line(text: str, score: float, box) -> TextLine:
    corners = tuple((float(x), float(y)) for x, y in box)
    xs, ys = zip(*corners, strict=True)
    bounds = (min(xs), min(ys), max(xs), max(ys))
    return TextLine(str(text).strip(), float(score), *bounds, corners if len(corners) == 4 else ())


def read_package(
    pixels: np.ndarray, settings: Settings, *, origin: Point = (0, 0), scale: float = 1
) -> OcrResult:
    """`origin` and `scale` say where an enlarged cut-out sits, so positions fit the whole photo."""
    try:
        lines = ENGINES[settings.ocr_engine](pixels)
    except ImportError:
        logger.warning("The text reader %s is not installed.", settings.ocr_engine)
        return OcrResult((), None, None, None, available=False)
    if origin != (0, 0) or scale != 1:
        lines = [_moved(line, origin, scale) for line in lines]
    return parse_fields(lines)


def read_photo(pixels: np.ndarray, settings: Settings) -> OcrResult:
    longest = max(pixels.shape[:2])
    if longest >= _SMALL_SIDE:
        return read_package(pixels, settings)
    scale = _ENLARGED_SIDE / longest
    larger = cv2.resize(pixels, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return read_package(larger, settings, scale=scale)


def read_stamp(pixels: np.ndarray, settings: Settings, *, turned: bool) -> OcrResult:
    """Reads a small copy of the photo, for stamped batch numbers and dates.

    `turned` is for print that runs up or down the package, often along the edge of a strip.
    The engine turns upside down lines by itself, so one quarter is enough.
    """
    height = pixels.shape[0]
    scale = _STAMP_SIDE / max(pixels.shape[:2])
    way = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    small = cv2.resize(pixels, None, fx=scale, fy=scale, interpolation=way)
    if not turned:
        return read_package(small, settings, scale=scale)
    # Labels and values are matched while the print is level. Only then are places turned back.
    found = read_package(cv2.rotate(small, cv2.ROTATE_90_CLOCKWISE), settings)

    def back(x: float, y: float) -> Point:
        return (y / scale, height - x / scale)

    fields = {name: getattr(found, name) for name in FIELDS}
    return replace(
        found,
        lines=tuple(_placed(line, back) for line in found.lines),
        **{
            name: replace(field, area=tuple(back(*corner) for corner in field.area))
            for name, field in fields.items()
            if field
        },
    )


def _moved(line: TextLine, origin: Point, scale: float) -> TextLine:
    return _placed(line, lambda x, y: (x / scale + origin[0], y / scale + origin[1]))


def _placed(line: TextLine, move: Callable[[float, float], Point]) -> TextLine:
    ends = (move(line.left, line.top), move(line.right, line.bottom))
    (left, right), (top, bottom) = (sorted(values) for values in zip(*ends, strict=True))
    corners = tuple(move(*corner) for corner in line.corners)
    return TextLine(line.text, line.confidence, left, top, right, bottom, corners)
