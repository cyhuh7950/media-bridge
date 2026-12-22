"""The test lab sends photos straight to the OCR provider, so it cleans them too."""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from PIL import Image

from media_bridge_control.test_lab import TestLabService as Service

SECRET = b"SYNTHETIC-LOCATION"


def photo() -> bytes:
    exif = Image.Exif()
    exif[0x0112] = 6
    exif.get_ifd(0x8825).update({1: "N", 2: (37.0, 33.0, 59.0), 29: SECRET.decode()})
    output = BytesIO()
    Image.new("RGB", (64, 48), "blue").save(output, format="JPEG", exif=exif)
    return output.getvalue()


async def extract(data: bytes, mime_type: str) -> list[bytes]:
    bodies: list[bytes] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(request.content)
        return httpx.Response(200, json={"text": "Invoice"})

    unused: Any = None
    service = Service(
        gateway_client=unused, database=unused, security=unused, secret_resolver=unused
    )
    provider: Any = SimpleNamespace(endpoint="https://ocr.example/v1", model_id=None)
    request: Any = SimpleNamespace(filename="photo", declared_mime=mime_type)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        text = await service._extract(client, provider, "synthetic", data, request)
    assert text == "Invoice"
    return bodies


async def test_photo_location_is_removed() -> None:
    assert SECRET in photo()

    [body] = await extract(photo(), "image/jpeg")

    assert SECRET not in body
    assert b"Exif" not in body
    assert b"Content-Type: image/jpeg" in body


async def test_pdf_is_sent_unchanged() -> None:
    [body] = await extract(b"%PDF-1.7 synthetic", "application/pdf")

    assert b"%PDF-1.7 synthetic" in body


async def test_unreadable_image_is_not_sent() -> None:
    with pytest.raises(ValueError, match="image cannot be read"):
        await extract(b"not an image", "image/jpeg")
