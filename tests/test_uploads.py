"""Validation of untrusted files."""

import struct
import zlib
from io import BytesIO

import numpy as np
import pytest
from app.config import Settings
from app.errors import ApiError
from app.services.uploads import prepare_upload
from PIL import Image
from sample_images import to_bytes

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)


def _photo(width=800, height=600) -> np.ndarray:
    """Left half red, right half blue, so turning the photo is easy to see."""
    photo = np.zeros((height, width, 3), np.uint8)
    photo[:, : width // 2, 0] = 220
    photo[:, width // 2 :, 2] = 220
    return photo


def _refusal(data: bytes, settings: Settings = SETTINGS) -> ApiError:
    with pytest.raises(ApiError) as caught:
        prepare_upload(data, settings)
    return caught.value


@pytest.mark.parametrize(("image_format", "extension"), [("JPEG", "jpg"), ("PNG", "png")])
def test_jpeg_and_png_are_accepted(image_format, extension):
    image = prepare_upload(to_bytes(_photo(), image_format), SETTINGS)
    assert image.extension == extension
    assert image.pixels.shape == (600, 800, 3)
    assert Image.open(BytesIO(image.encode())).format == image_format


def test_other_files_are_refused_after_yolo_changed_how_pillow_opens_them(monkeypatch):
    """It looks for a HEIC reader when Pillow does not know a file, and none is installed."""

    def patched(*_args, **_kwargs):
        raise ModuleNotFoundError("No module named 'pi_heif'")

    data = to_bytes(_photo(), "GIF")
    monkeypatch.setattr(Image, "open", patched)
    assert _refusal(data).code == "unsupported_file_type"


@pytest.mark.parametrize("image_format", ["GIF", "BMP", "WEBP", "TIFF"])
def test_other_image_types_are_refused(image_format):
    error = _refusal(to_bytes(_photo(), image_format))
    assert (error.status_code, error.code) == (415, "unsupported_file_type")


@pytest.mark.parametrize(
    "data", [b"hello", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"%PDF-1.7", b"MZ\x90\x00"]
)
def test_files_that_are_not_images_are_refused(data):
    assert _refusal(data).code == "unsupported_file_type"


def test_empty_file_is_refused():
    assert _refusal(b"").code == "empty_file"


@pytest.mark.parametrize("image_format", ["JPEG", "PNG"])
def test_damaged_photo_is_refused(image_format):
    data = to_bytes(
        np.random.default_rng(0).integers(0, 255, (600, 800, 3), np.uint8), image_format
    )
    error = _refusal(data[: len(data) // 2])
    assert (error.status_code, error.code) == (422, "unreadable_image")


def test_file_over_the_size_limit_is_refused():
    data = to_bytes(_photo())
    exact = Settings(_env_file=None, jwt_secret="x" * 32, max_upload_bytes=len(data))
    assert prepare_upload(data, exact)
    error = _refusal(data + b"\0", exact)
    assert (error.status_code, error.code) == (413, "file_too_large")


@pytest.mark.parametrize("side", [8000, 60000])
def test_a_small_file_that_unpacks_to_a_huge_picture_is_refused(side):
    """The size is read from the header, so nothing is unpacked."""
    header = struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        )

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", b"") + chunk(b"IEND", b"")
    error = _refusal(png)
    assert (error.status_code, error.code) == (413, "too_many_pixels")


def test_phone_photo_is_turned_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # the camera was held sideways
    image = prepare_upload(to_bytes(_photo(), exif=exif), SETTINGS)
    assert image.pixels.shape == (800, 600, 3)
    assert (image.original_width, image.original_height) == (600, 800)
    assert image.pixels[50, 300, 0] > 150  # red is now at the top
    assert image.pixels[750, 300, 2] > 150  # blue is now at the bottom


@pytest.mark.parametrize("image_format", ["JPEG", "PNG"])
def test_location_metadata_is_not_kept(image_format):
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMaker"
    exif.get_ifd(0x8825)[1] = "N"
    sent = to_bytes(_photo(), image_format, exif=exif)
    assert b"SecretCameraMaker" in sent
    stored = prepare_upload(sent, SETTINGS).encode()
    assert b"SecretCameraMaker" not in stored
    assert not Image.open(BytesIO(stored)).getexif()


def test_anything_hidden_after_the_image_is_dropped():
    sent = to_bytes(_photo()) + b"<script>alert(1)</script>"
    assert b"<script>" not in prepare_upload(sent, SETTINGS).encode()


def test_very_large_photo_is_shrunk_but_its_real_size_is_remembered():
    image = prepare_upload(to_bytes(_photo(6000, 4500)), SETTINGS)
    assert max(image.pixels.shape) <= 4096
    assert (image.original_width, image.original_height) == (6000, 4500)


def test_transparent_parts_become_white():
    picture = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    buffer = BytesIO()
    picture.save(buffer, "PNG")
    assert prepare_upload(buffer.getvalue(), SETTINGS).pixels.min() == 255


def test_sixteen_bit_grey_keeps_its_shades():
    buffer = BytesIO()
    Image.fromarray(np.full((600, 600), 30000, np.uint16)).save(buffer, "PNG")
    assert abs(int(prepare_upload(buffer.getvalue(), SETTINGS).pixels[0, 0, 0]) - 117) <= 1


def test_phone_jpeg_holding_several_pictures_is_accepted():
    """Some phones save "MPO" files: a normal JPEG with extra pictures attached."""
    buffer = BytesIO()
    Image.fromarray(_photo()).save(
        buffer, "MPO", save_all=True, append_images=[Image.fromarray(_photo())]
    )
    assert prepare_upload(buffer.getvalue(), SETTINGS).extension == "jpg"
