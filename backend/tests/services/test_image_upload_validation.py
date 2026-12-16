"""Unit tests for raster image upload validation."""
import base64
import io
import os

import pytest
from fastapi import HTTPException
from PIL import Image

from app.services.image_upload_validation import validate_and_reencode_image

MINI_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def test_rejects_non_image_bytes():
    with pytest.raises(HTTPException) as exc:
        validate_and_reencode_image(b"not an image")
    assert exc.value.status_code == 400


def test_rejects_svg():
    with pytest.raises(HTTPException):
        validate_and_reencode_image(
            b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'
        )


def test_strips_trailing_payload_from_jpeg():
    body, mime = validate_and_reencode_image(MINI_PNG + b"EVILPAYLOAD")
    assert mime == "image/png"
    Image.open(__import__("io").BytesIO(body)).verify()
    assert b"EVILPAYLOAD" not in body


def test_accepts_valid_png():
    body, mime = validate_and_reencode_image(MINI_PNG)
    assert mime == "image/png"
    assert len(body) > 0

def test_size_limit_message_is_readable():
    with pytest.raises(HTTPException) as exc:
        validate_and_reencode_image(b"x" * 2_000_001)
    assert exc.value.detail == "Image must be at most 2 MB"


def test_accepts_an_image_of_about_one_megabyte():
    buf = io.BytesIO()
    Image.frombytes("RGB", (600, 600), os.urandom(600 * 600 * 3)).save(buf, format="PNG")
    assert len(buf.getvalue()) > 1_000_000

    _, mime = validate_and_reencode_image(buf.getvalue())

    assert mime == "image/png"
