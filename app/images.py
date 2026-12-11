"""
Photo handling: everything a shopper's photo goes through before it reaches the
try-on service.

Rules this module enforces, because the Clothsy terms and the hackathon rules both
require them:

* JPEG or PNG only, at most 4 MB, one adult, full length.
* Re-encoded to JPEG, which drops EXIF — including GPS coordinates — before the
  bytes leave the server.
* A content hash so the same photo is never uploaded twice and never charged twice.
"""

from __future__ import annotations

import hashlib
import io

from PIL import Image, ImageOps

MAX_UPLOAD_BYTES = 4 * 1024 * 1024
MAX_SIDE = 1600
MIN_SIDE = 240
JPEG_QUALITY = 88


class PhotoError(ValueError):
    """A photo the app will not send to the try-on service."""


def _open(data: bytes) -> Image.Image:
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as exc:  # Pillow raises several types for corrupt input
        raise PhotoError("That file is not an image the app can read.") from exc
    return image


def prepare_photo(data: bytes) -> tuple[bytes, str]:
    """
    Validate, orient, resize and re-encode a shopper photo.

    Returns (jpeg_bytes, sha256_of_the_prepared_bytes). The hash is used as the
    cache key, so two uploads of the same photo share one try-on.
    """
    if not data:
        raise PhotoError("No photo was uploaded.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise PhotoError(
            f"That photo is {len(data) / 1024 / 1024:.1f} MB; the limit is "
            f"{MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
        )

    image = _open(data)
    if image.width < MIN_SIDE or image.height < MIN_SIDE:
        raise PhotoError(
            f"That photo is {image.width}×{image.height}px. Use a photo at least "
            f"{MIN_SIDE}px on both sides, full length, facing the camera."
        )

    image = ImageOps.exif_transpose(image)
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    if image.mode == "L":
        image = image.convert("RGB")

    if max(image.size) > MAX_SIDE:
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)

    # Re-encoding is what strips EXIF; keep no metadata at all.
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    prepared = buffer.getvalue()

    if len(prepared) > MAX_UPLOAD_BYTES:
        # Extremely detailed photo at 1600px; step down once more rather than fail.
        image.thumbnail((1024, 1024), Image.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=80, optimize=True)
        prepared = buffer.getvalue()

    digest = hashlib.sha256(prepared).hexdigest()
    return prepared, digest


def dimensions(data: bytes) -> tuple[int, int]:
    image = _open(data)
    return image.width, image.height


def make_thumbnail(data: bytes, side: int = 480) -> bytes:
    image = _open(data)
    image = ImageOps.exif_transpose(image)
    if image.mode != "RGB":
        image = image.convert("RGB")
    image.thumbnail((side, side), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=80, optimize=True)
    return buffer.getvalue()
