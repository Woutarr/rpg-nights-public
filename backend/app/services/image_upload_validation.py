"""Validate uploaded raster images and re-encode to strip non-image payloads."""
from __future__ import annotations

import io

from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError

from app.core.config import settings

ALLOWED_IMAGE_MIMES = frozenset({"image/png", "image/jpeg", "image/webp"})

_FORMAT_TO_MIME = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
}

_FORMAT_SAVE_KWARGS: dict[str, dict] = {
    "PNG": {"optimize": True},
    "JPEG": {"quality": 85, "optimize": True},
    "WEBP": {"quality": 85, "method": 4},
}


def _too_large_detail() -> str:
    return f"Image must be at most {settings.MEDIA_MAX_ICON_BYTES / 1_000_000:g} MB"


def validate_and_reencode_image(file_bytes: bytes) -> tuple[bytes, str]:
    """Decode image bytes, enforce limits, and return re-encoded bytes and mime type."""
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image file is empty",
        )
    if len(file_bytes) > settings.MEDIA_MAX_ICON_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_too_large_detail(),
        )
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img.load()
            width, height = img.size
            max_dim = settings.MEDIA_MAX_IMAGE_DIMENSION
            if width > max_dim or height > max_dim:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Image dimensions must be at most {max_dim}px",
                )
            fmt = (img.format or "").upper()
            if fmt not in _FORMAT_TO_MIME:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image must be PNG, JPEG, or WebP",
                )
            if fmt in ("JPEG", "WEBP"):
                img = img.convert("RGB")
            elif fmt == "PNG" and img.mode not in ("RGB", "RGBA", "L", "P"):
                img = img.convert("RGBA")
            buf = io.BytesIO()
            img.save(buf, format=fmt, **_FORMAT_SAVE_KWARGS[fmt])
            out = buf.getvalue()
    except HTTPException:
        raise
    except UnidentifiedImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not a valid image",
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not a valid image",
        ) from exc

    if len(out) > settings.MEDIA_MAX_ICON_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_too_large_detail(),
        )
    return out, _FORMAT_TO_MIME[fmt]