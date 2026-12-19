"""Stand-ins for the text reader, so API tests do not load any model."""

from app.services import ocr
from app.services.ocr import TextLine

GENUINE = ("Samplomol 500", "BATCH SMP2401A", "MFG 03/2025 EXP 02/2028")
WRONG_DATE = ("Samplomol 500", "BATCH SMP2401A", "MFG 03/2025 EXP 02/2030")
WRONG_BATCH = ("Samplomol 650", "BATCH SMP2401A", "MFG 03/2025 EXP 02/2028")
UNKNOWN_BATCH = ("Samplomol 500", "BATCH ZZZ99999", "MFG 03/2025 EXP 02/2028")
EXPIRED = ("Samplomol 500", "BATCH SMP2100X", "MFG 02/2021 EXP 01/2024")


def lines(*texts: str, confidence: float = 0.97) -> list[TextLine]:
    """Print from top to bottom, the first line largest."""
    return [
        TextLine(text, confidence, 0, i * 100, 10 * len(text), i * 100 + (60 if i == 0 else 20))
        for i, text in enumerate(texts)
    ]


def package_says(monkeypatch, *texts: str, confidence: float = 0.97) -> None:
    read = lines(*texts, confidence=confidence)
    monkeypatch.setitem(ocr.ENGINES, "rapidocr", lambda _pixels: read)


def text_reader_breaks(monkeypatch) -> None:
    def fail(_pixels):
        raise RuntimeError("model crashed on private text SMP2401A")

    monkeypatch.setitem(ocr.ENGINES, "rapidocr", fail)
