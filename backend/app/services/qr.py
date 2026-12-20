"""Reads a QR code on the package, if there is one.

Anyone can print a QR code, so it never proves that a medicine is genuine. It can add a batch
number that the print does not show, and it can contradict the print.
"""

import logging
import re
from dataclasses import dataclass

import cv2
import numpy as np

from app.services.parsing import normalize_batch

logger = logging.getLogger("mediguard")
MAX_PAYLOAD = 250
_SIDE = 1600
_BATCH = re.compile(
    r"(?<![A-Z])(?:BATCH|LOT|BN)(?:[\s_.\-]*(?:NO|NUMBER|NUM))?\s*[=:]\s*([A-Z0-9][A-Z0-9/\-]{2,19})",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class QrResult:
    payload: str | None = None  # the first 250 characters
    batch: str | None = None  # as written in the code

    @property
    def found(self) -> bool:
        return self.payload is not None

    @property
    def batch_value(self) -> str | None:
        return normalize_batch(self.batch) if self.batch else None


def read_qr(pixels: np.ndarray) -> QrResult:
    """The first code that can be decoded. A code that breaks the decoder counts as none."""
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    scale = _SIDE / max(gray.shape)
    smaller = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    for image in (smaller, gray) if scale < 1 else (gray,):
        try:
            found, payloads, _, _ = cv2.QRCodeDetector().detectAndDecodeMulti(image)
        except cv2.error:
            logger.warning("A QR code could not be decoded.")
            continue
        payload = next((text for text in payloads if text), None) if found else None
        if payload:
            return parse_payload(payload)
    return QrResult()


def parse_payload(payload: str) -> QrResult:
    batch = _BATCH.search(payload)
    # Control characters have no place in text that is shown and stored.
    shown = "".join(c if c.isprintable() else " " for c in payload).strip()
    return QrResult(shown[:MAX_PAYLOAD], batch.group(1) if batch else None)
