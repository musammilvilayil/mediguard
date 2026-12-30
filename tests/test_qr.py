"""QR codes are evidence, never proof (X4)."""

import cv2
import numpy as np
import pytest
from app.services.parsing import TextLine, parse_fields
from app.services.qr_decoder import MAX_PAYLOAD, parse_payload, read_qr
from app.services.verification import _with_qr


def with_code(payload: str, side: int = 300) -> np.ndarray:
    """A grey photo with a QR code on it."""
    code = cv2.QRCodeEncoder.create().encode(payload)
    code = cv2.copyMakeBorder(code, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    photo = np.full((900, 1200, 3), 170, np.uint8)
    large = cv2.resize(code, (side, side), interpolation=cv2.INTER_NEAREST)
    photo[300 : 300 + side, 450 : 450 + side] = large[:, :, None]
    return photo


def test_a_code_on_a_photo_is_decoded():
    found = read_qr(with_code("https://sample.example/p?batch=SMP2401A"))
    assert found.payload == "https://sample.example/p?batch=SMP2401A"
    assert found.batch == "SMP2401A"


def test_a_photo_without_a_code():
    assert read_qr(np.full((900, 1200, 3), 170, np.uint8)).found is False


@pytest.mark.parametrize(
    ("payload", "batch"),
    [
        ("batch=SMP2401A", "SMP2401A"),
        ("GTIN:0123;LOT: ab-12/3;EXP:2028", "ab-12/3"),
        ("BN=X99", "X99"),
        ("Batch No: T1234\nExp: 02/2028", "T1234"),
        ("SUBN=X99", None),
        ("a slot: 1234", None),
        ("https://sample.example", None),
    ],
)
def test_batch_number_in_the_payload(payload, batch):
    assert parse_payload(payload).batch == batch


def test_long_payloads_are_cut_but_the_batch_is_still_found():
    found = parse_payload("x" * 400 + " batch=SMP2401A")
    assert len(found.payload) == MAX_PAYLOAD
    assert found.batch == "SMP2401A"


def test_control_characters_do_not_get_through():
    assert parse_payload("a\x00b\nc").payload == "a b c"


def _line(text: str) -> TextLine:
    return TextLine(text, 0.95, 0, 0, 100, 20)


def test_the_code_fills_in_a_batch_number_that_is_not_printed():
    text = _with_qr(parse_fields([_line("Samplomol")]), parse_payload("batch=SMP-2401A"))
    assert (text.batch_number.value, text.batch_number.source) == ("SMP2401A", "qr")


def test_the_code_does_not_replace_a_printed_batch_number():
    text = _with_qr(parse_fields([_line("BATCH T1234")]), parse_payload("batch=SMP2401A"))
    assert (text.batch_number.value, text.batch_number.source) == ("T1234", "photo")


def test_two_codes_on_one_photo():
    photo = with_code("https://sample.example")
    photo[300:600, 50:350] = with_code("batch=SMP2401A")[300:600, 450:750]
    assert read_qr(photo).batch == "SMP2401A"


def test_a_broken_decoder_does_not_stop_the_check(monkeypatch):
    class Broken:
        def detectAndDecode(self, _image):
            raise cv2.error("made up")

    monkeypatch.setattr(cv2, "QRCodeDetector", Broken)
    assert read_qr(with_code("batch=SMP2401A")).found is False
