"""Photo preparation: validation, resizing, and the EXIF strip that privacy depends on."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app import images
from app.images import PhotoError, dimensions, make_thumbnail, prepare_photo


def jpeg_bytes(size=(800, 1200), colour=(200, 180, 170), exif: bool = False) -> bytes:
    image = Image.new("RGB", size, colour)
    buffer = io.BytesIO()
    if exif:
        data = Image.Exif()
        data[271] = "TestCamera"  # Make
        data[272] = "Model X"  # Model
        data[0x010E] = "private note"  # ImageDescription
        image.save(buffer, format="JPEG", exif=data)
    else:
        image.save(buffer, format="JPEG")
    return buffer.getvalue()


def test_photo_is_reencoded_as_jpeg_and_hashed():
    prepared, digest = prepare_photo(jpeg_bytes())
    assert prepared[:2] == b"\xff\xd8", "output should be a JPEG"
    assert len(digest) == 64
    width, height = dimensions(prepared)
    assert max(width, height) <= images.MAX_SIDE


def test_exif_is_stripped():
    prepared, _ = prepare_photo(jpeg_bytes(exif=True))
    reopened = Image.open(io.BytesIO(prepared))
    assert not dict(reopened.getexif()), "EXIF must not survive re-encoding"


def test_png_is_accepted_and_converted():
    buffer = io.BytesIO()
    Image.new("RGBA", (700, 1000), (120, 140, 160, 255)).save(buffer, format="PNG")
    prepared, _ = prepare_photo(buffer.getvalue())
    assert prepared[:2] == b"\xff\xd8"


def test_small_photo_is_rejected_with_advice():
    with pytest.raises(PhotoError) as error:
        prepare_photo(jpeg_bytes(size=(120, 160)))
    assert "at least" in str(error.value)


def test_corrupt_file_is_rejected():
    with pytest.raises(PhotoError):
        prepare_photo(b"this is not an image at all")


def test_empty_upload_is_rejected():
    with pytest.raises(PhotoError):
        prepare_photo(b"")


def test_oversize_upload_is_rejected(monkeypatch):
    monkeypatch.setattr(images, "MAX_UPLOAD_BYTES", 1024)
    with pytest.raises(PhotoError) as error:
        prepare_photo(jpeg_bytes())
    assert "limit is" in str(error.value)


def test_large_photo_is_resized_not_rejected():
    prepared, _ = prepare_photo(jpeg_bytes(size=(3000, 4000)))
    width, height = dimensions(prepared)
    assert max(width, height) <= images.MAX_SIDE
    assert len(prepared) <= images.MAX_UPLOAD_BYTES


def test_hash_is_stable_and_content_addressed():
    first, hash_one = prepare_photo(jpeg_bytes())
    second, hash_two = prepare_photo(jpeg_bytes())
    assert first == second
    assert hash_one == hash_two

    _, other = prepare_photo(jpeg_bytes(colour=(10, 20, 30)))
    assert other != hash_one


def test_thumbnail_is_square_bounded():
    thumb = make_thumbnail(jpeg_bytes(size=(2000, 1000)))
    width, height = dimensions(thumb)
    assert max(width, height) <= 480
    assert width > height
