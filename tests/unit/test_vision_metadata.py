"""Photos leave for conversion providers without location or other metadata."""

from __future__ import annotations

import base64
import json
import time
from email import message_from_bytes
from io import BytesIO
from random import Random
from typing import Any

import httpx
import pytest
from PIL import Image, ImageChops, ImageFilter, ImageStat
from PIL.PngImagePlugin import PngInfo

from media_bridge.backends import (
    AnthropicVisionBackend,
    BackendStatus,
    OcrResult,
    OpenAICompatibleVisionBackend,
    UpstageOcrBackend,
    VisionResult,
)

SECRET = b"SYNTHETIC-LOCATION"
XMP = b'<x:xmpmeta xmlns:x="adobe:ns:meta/">' + SECRET + b"</x:xmpmeta>"
ICC = b"synthetic colour profile".ljust(128, b"\0")
GPS_IFD = 0x8825
ORIENTATION = 0x0112


def scene(size: tuple[int, int] = (320, 240)) -> Image.Image:
    """A detailed picture whose four corners all differ."""

    across = Image.linear_gradient("L").resize(size)
    down = Image.linear_gradient("L").rotate(90).resize(size)
    # The same noise every time: random pixels can spell a metadata marker by chance.
    noise = Image.frombytes("L", size, Random(0).randbytes(size[0] * size[1]))  # noqa: S311
    texture = noise.filter(ImageFilter.GaussianBlur(2))
    return Image.merge("RGB", (across, down, texture))


def exif(orientation: int = 1) -> Image.Exif:
    tags = Image.Exif()
    tags[ORIENTATION] = orientation
    tags[0x010E] = SECRET.decode()
    tags.get_ifd(GPS_IFD).update(
        {1: "N", 2: (37.0, 33.0, 59.0), 3: "E", 4: (126.0, 58.0, 41.0), 29: SECRET.decode()}
    )
    return tags


def encode(image: Image.Image, image_format: str, orientation: int = 1) -> bytes:
    options: dict[str, Any] = {"exif": exif(orientation), "icc_profile": ICC}
    if image_format in {"JPEG", "WEBP"}:
        options |= {"xmp": XMP, "quality": 92}
    if image_format == "JPEG":
        options["comment"] = SECRET
    if image_format == "PNG":
        options["pnginfo"] = PngInfo()
        options["pnginfo"].add_text("Location", SECRET.decode())
    output = BytesIO()
    image.save(output, format=image_format, **options)
    # Phones append whole files, such as motion clips, after the picture itself.
    return output.getvalue() + (SECRET if image_format == "JPEG" else b"")


async def send(
    data: bytes, mime_type: str, provider: str = "anthropic"
) -> tuple[VisionResult, list[tuple[str, bytes]]]:
    sent: list[tuple[str, bytes]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        content = json.loads(request.content)["messages"][0]["content"]
        if provider == "anthropic":
            source = content[0]["source"]
            sent.append((source["media_type"], base64.b64decode(source["data"])))
            return httpx.Response(200, json={"content": [{"type": "text", "text": "A photo"}]})
        header, encoded = content[1]["image_url"]["url"].split(",", 1)
        sent.append((header[5:].removesuffix(";base64"), base64.b64decode(encoded)))
        return httpx.Response(200, json={"choices": [{"message": {"content": "A photo"}}]})

    kind = AnthropicVisionBackend if provider == "anthropic" else OpenAICompatibleVisionBackend
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        backend = kind(
            endpoint="https://vision.example/v1",
            model="synthetic",
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=client,
        )
        result = await backend.describe(data=data, mime_type=mime_type, profile="generic")
    return result, sent


async def send_ocr(data: bytes, mime_type: str) -> tuple[OcrResult, list[tuple[str, bytes]]]:
    sent: list[tuple[str, bytes]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        header = b"Content-Type: " + request.headers["content-type"].encode() + b"\r\n\r\n"
        for part in message_from_bytes(header + request.content).walk():
            if part.get_param("name", header="content-disposition") == "document":
                body = part.get_payload(decode=True)
                assert isinstance(body, bytes)
                sent.append((part.get_content_type(), body))
        return httpx.Response(200, json={"text": "Invoice"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        backend = UpstageOcrBackend(
            endpoint="https://ocr.example/v1",
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=client,
        )
        result = await backend.extract(data=data, mime_type=mime_type, filename=None)
    return result, sent


def assert_clean(data: bytes) -> None:
    for marker in (SECRET, b"Exif", b"EXIF", b"eXIf", b"xmpmeta", b"tEXt"):
        assert marker not in data
    with Image.open(BytesIO(data)) as image:
        assert not image.getexif()
        assert not image.getexif().get_ifd(GPS_IFD)


@pytest.mark.parametrize("provider", ["anthropic", "openai"])
@pytest.mark.parametrize("size", [(320, 240), (2100, 1400)])
@pytest.mark.parametrize("image_format", ["JPEG", "PNG", "WEBP"])
async def test_location_never_reaches_the_provider(
    image_format: str, size: tuple[int, int], provider: str
) -> None:
    original = encode(scene(size), image_format)
    assert SECRET in original

    result, [(mime_type, data)] = await send(
        original, f"image/{image_format.lower()}", provider
    )

    assert result.status is BackendStatus.SUCCESS
    assert_clean(data)
    with Image.open(BytesIO(data)) as image:
        assert image.get_format_mimetype() == mime_type


@pytest.mark.parametrize("image_format", ["JPEG", "PNG", "WEBP"])
async def test_location_never_reaches_the_ocr_provider(image_format: str) -> None:
    original = encode(scene((2100, 1400)), image_format, orientation=6)
    assert SECRET in original

    result, [(mime_type, data)] = await send_ocr(original, f"image/{image_format.lower()}")

    assert (result.status, result.text) == (BackendStatus.SUCCESS, "Invoice")
    assert_clean(data)
    with Image.open(BytesIO(data)) as image:
        assert image.get_format_mimetype() == mime_type
        # Text is read from the full size picture, turned upright.
        assert (image.format, image.size) == (image_format, (1400, 2100))


async def test_pdf_reaches_the_ocr_provider_unchanged() -> None:
    _, sent = await send_ocr(b"%PDF-1.7 synthetic", "application/pdf")

    assert sent == [("application/pdf", b"%PDF-1.7 synthetic")]


@pytest.mark.parametrize("data", [b"not an image", b"%PDF-1.7 synthetic"])
async def test_unreadable_image_is_not_sent_to_the_ocr_provider(data: bytes) -> None:
    result, sent = await send_ocr(data, "image/png")

    assert (result.status, result.error_code) == (BackendStatus.FAILURE, "invalid_image")
    assert result.evidence is None
    assert sent == []


async def test_large_webp_does_not_hold_up_the_request() -> None:
    original = encode(scene((4000, 3000)), "WEBP")
    started = time.process_time()

    await send_ocr(original, "image/webp")

    # The default lossless settings need more than 20 seconds of work here.
    assert time.process_time() - started < 10


@pytest.mark.parametrize("image_format", ["PNG", "WEBP"])
async def test_small_image_keeps_every_pixel(image_format: str) -> None:
    original = encode(scene(), image_format)

    _, [(_, data)] = await send(original, f"image/{image_format.lower()}")

    with Image.open(BytesIO(original)) as before, Image.open(BytesIO(data)) as after:
        assert after.convert("RGB").tobytes() == before.convert("RGB").tobytes()
        assert after.info.get("icc_profile") == before.info.get("icc_profile")


@pytest.mark.parametrize("orientation", range(1, 9))
async def test_small_photo_keeps_its_direction_and_quality(orientation: int) -> None:
    original = encode(scene(), "JPEG", orientation)

    _, [(_, data)] = await send(original, "image/jpeg")

    assert_clean(data)
    with Image.open(BytesIO(original)) as before, Image.open(BytesIO(data)) as after:
        turn = {
            2: Image.Transpose.FLIP_LEFT_RIGHT,
            3: Image.Transpose.ROTATE_180,
            4: Image.Transpose.FLIP_TOP_BOTTOM,
            5: Image.Transpose.TRANSPOSE,
            6: Image.Transpose.ROTATE_270,
            7: Image.Transpose.TRANSVERSE,
            8: Image.Transpose.ROTATE_90,
        }.get(orientation)
        shown = before.transpose(turn) if turn is not None else before.copy()
        assert after.size == shown.size
        assert after.quantization == before.quantization
        assert after.info["icc_profile"] == ICC
        assert max(ImageStat.Stat(ImageChops.difference(shown, after)).mean) < 1


async def test_transparency_is_kept() -> None:
    image = scene().convert("RGBA")
    image.putalpha(Image.linear_gradient("L").resize(image.size))

    _, [(_, data)] = await send(encode(image, "PNG"), "image/png")

    with Image.open(BytesIO(data)) as after:
        assert after.convert("RGBA").tobytes() == image.tobytes()


async def test_phone_photo_with_an_embedded_second_picture() -> None:
    output = BytesIO()
    scene().save(
        output,
        format="MPO",
        save_all=True,
        append_images=[scene((160, 120))],
        exif=exif(6),
    )

    _, [(mime_type, data)] = await send(output.getvalue(), "image/jpeg")

    assert mime_type == "image/jpeg"
    assert_clean(data)
    with Image.open(BytesIO(data)) as after:
        assert (after.format, after.size) == ("JPEG", (240, 320))


@pytest.mark.parametrize(
    "data", [b"not an image", encode(scene(), "JPEG")[:3000]], ids=["other", "cut"]
)
async def test_image_that_cannot_be_cleaned_is_not_sent(data: bytes) -> None:
    result, sent = await send(data, "image/jpeg")

    assert (result.status, result.error_code) == (BackendStatus.FAILURE, "invalid_image")
    assert sent == []
