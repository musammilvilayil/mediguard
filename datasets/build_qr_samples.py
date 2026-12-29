"""Draws the sample codes for the QR scanner. Every product, batch and number in them is invented.

    python datasets/build_qr_samples.py

They are written to datasets/qr_samples, for tests with a camera, and to frontend/public/samples,
where the scanner page offers them to people who have no package at hand.
"""

from pathlib import Path

import zxingcpp
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = (ROOT / "datasets" / "qr_samples", ROOT / "frontend" / "public" / "samples" / "codes")
# file name -> text, kind of code. GS1 writes its text with the field numbers in brackets.
CODES = {
    "registered-batch": ("(01)09520000000011(17)280229(10)SMP2401A", "DataMatrix"),
    "registered-package": ("(01)09520000000011(17)280229(10)SMP2401A(21)DEMO0001", "QRCode"),
    "other-expiry-date": ("(01)09520000000011(17)300228(10)SMP2401A", "DataMatrix"),
    "unknown-batch": ("(01)09520000000011(17)291031(10)SMP9999Z", "QRCode"),
    "no-medicine": ("https://example.com/menu", "QRCode"),
}


def draw(text: str, kind: str) -> Image.Image:
    code = zxingcpp.create_barcode(
        text, getattr(zxingcpp.BarcodeFormat, kind), gs1=text.startswith("(")
    )
    picture = Image.fromarray(code.to_image(scale=10)).convert("L")
    return ImageOps.expand(picture, border=40, fill=255)  # readers need a white edge


def main() -> None:
    for folder in FOLDERS:
        folder.mkdir(parents=True, exist_ok=True)
        for name, (text, kind) in CODES.items():
            draw(text, kind).save(folder / f"{name}.png", optimize=True)
        print(f"{len(CODES)} codes in {folder.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
