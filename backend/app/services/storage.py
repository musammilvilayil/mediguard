"""Private photo storage. This folder is never served as static files."""

import logging
import uuid
from io import BytesIO
from pathlib import Path

from PIL import Image

from app.config import Settings
from app.errors import ApiError
from app.services.uploads import PreparedImage

logger = logging.getLogger("mediguard")
MEDIA_TYPES = {".jpg": "image/jpeg", ".png": "image/png"}


def save_image(image: PreparedImage, settings: Settings) -> str:
    """Stores the photo under a random name and returns that name."""
    name = f"{uuid.uuid4().hex}.{image.extension}"
    path = settings.storage_dir / name
    try:
        settings.storage_dir.mkdir(parents=True, exist_ok=True)
        path.write_bytes(image.encode())
    except OSError as exc:
        delete_image(name, settings)
        logger.error("Could not store a photo: %s", type(exc).__name__)
        raise ApiError(
            503,
            "storage_unavailable",
            "The photo could not be saved. Nothing was verified. Try again in a moment.",
            retryable=True,
        ) from None
    return name


def find_image(name: str, settings: Settings) -> Path | None:
    """The stored file, or None if it is missing or the name points outside the folder."""
    root = settings.storage_dir.resolve()
    path = (root / name).resolve()
    if path.parent != root or path.suffix not in MEDIA_TYPES or not path.is_file():
        return None
    return path


def small_copy(path: Path, side: int = 320) -> bytes:
    """A small JPEG of a stored photo. Made each time, so no second copy has to be deleted."""
    buffer = BytesIO()
    with Image.open(path) as photo:
        photo.draft("RGB", (side, side))  # lets a large JPEG be read at a reduced size
        small = photo.convert("RGB")
    small.thumbnail((side, side))
    small.save(buffer, "JPEG", quality=80)
    return buffer.getvalue()


def delete_image(name: str, settings: Settings) -> bool:
    """True when the photo is gone."""
    try:
        (settings.storage_dir / name).unlink(missing_ok=True)
    except OSError as exc:
        logger.error("Could not delete a stored photo: %s", type(exc).__name__)
        return False
    return True
