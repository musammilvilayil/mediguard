"""Turns untrusted uploaded bytes into a clean picture, or refuses them."""

from dataclasses import dataclass
from io import BytesIO

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import Settings
from app.errors import ApiError

ALLOWED_FORMATS = ("JPEG", "PNG")


@dataclass(frozen=True)
class PreparedImage:
    """Upright, RGB, without metadata, and no larger than `max_image_side`."""

    picture: Image.Image
    extension: str
    original_width: int
    original_height: int

    @property
    def pixels(self) -> np.ndarray:
        return np.asarray(self.picture)

    def encode(self) -> bytes:
        """A new file made from the pixels only.

        The sender's own bytes are never stored, so GPS position, other metadata and
        anything hidden after the image data are gone.
        """
        buffer = BytesIO()
        if self.extension == "png":
            self.picture.save(buffer, "PNG")
        else:
            self.picture.save(buffer, "JPEG", quality=95, subsampling=0)
        return buffer.getvalue()


def prepare_upload(data: bytes, settings: Settings) -> PreparedImage:
    if not data:
        raise ApiError(422, "empty_file", "The file is empty. Choose a photo and try again.")
    if len(data) > settings.max_upload_bytes:
        raise file_too_large(settings)

    image = _open(data)
    width, height = image.size
    if width * height > settings.max_image_pixels:
        raise _too_many_pixels()

    side = settings.max_image_side
    try:
        image.draft(None, (side, side))  # lets a huge JPEG be decoded at reduced size
        image.load()
        turned = ImageOps.exif_transpose(image)
        sideways = (turned.width > turned.height) != (image.width > image.height)
        picture = _to_rgb(turned)
    except (OSError, ValueError, SyntaxError):
        raise _unreadable() from None
    picture.thumbnail((side, side), Image.Resampling.LANCZOS)
    # A fresh image, because Pillow keeps the metadata on the one it opened.
    clean = Image.fromarray(np.array(picture))
    return PreparedImage(
        picture=clean,
        extension="png" if image.format == "PNG" else "jpg",
        original_width=height if sideways else width,
        original_height=width if sideways else height,
    )


def _open(data: bytes) -> Image.Image:
    """Decides the type from the content. The file name and declared type are ignored."""
    try:
        return Image.open(BytesIO(data), formats=ALLOWED_FORMATS)
    except (UnidentifiedImageError, ImportError):
        # ImportError: once YOLO is loaded, it makes Pillow try a HEIC reader that is not installed.
        raise ApiError(
            415,
            "unsupported_file_type",
            "This file is not a JPEG or PNG photo. Choose one of those.",
        ) from None
    except Image.DecompressionBombError:
        raise _too_many_pixels() from None
    except (OSError, ValueError, SyntaxError):
        raise _unreadable() from None


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode.startswith("I"):  # 16-bit greyscale; convert("RGB") would clip it to white
        image = Image.fromarray((np.asarray(image) >> 8).astype(np.uint8))
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        white = Image.new("RGBA", rgba.size, "white")
        return Image.alpha_composite(white, rgba).convert("RGB")
    return image.convert("RGB")


def file_too_large(settings: Settings) -> ApiError:
    limit = settings.max_upload_bytes / (1024 * 1024)
    return ApiError(
        413, "file_too_large", f"The photo is larger than {limit:g} MB. Use a smaller one."
    )


def _too_many_pixels() -> ApiError:
    return ApiError(
        413, "too_many_pixels", "The photo has too many pixels. Lower the camera resolution."
    )


def _unreadable() -> ApiError:
    return ApiError(
        422, "unreadable_image", "The photo is damaged and cannot be opened. Take it again."
    )
