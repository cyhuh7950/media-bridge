"""What the image description provider actually receives."""

from __future__ import annotations

import base64
import json
from io import BytesIO
from typing import Any

import httpx
import pytest
from PIL import Image

from media_bridge.backends import BackendStatus, OpenAICompatibleVisionBackend

OPENAI = "https://api.openai.com/v1/chat/completions"


async def send(
    data: bytes, mime_type: str, *, endpoint: str = OPENAI, model: str = "gpt-6-luna"
) -> dict[str, Any]:
    payloads: list[dict[str, Any]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        payloads.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "A photo"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        backend = OpenAICompatibleVisionBackend(
            endpoint=endpoint,
            model=model,
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=client,
        )
        result = await backend.describe(data=data, mime_type=mime_type, profile="generic")
    assert result.status is BackendStatus.SUCCESS
    return payloads[0]


def sent_image(payload: dict[str, Any]) -> tuple[str, bytes]:
    header, encoded = payload["messages"][0]["content"][1]["image_url"]["url"].split(",", 1)
    return header, base64.b64decode(encoded)


def picture(size: tuple[int, int], image_format: str, **options: Any) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, "blue").save(output, format=image_format, **options)
    return output.getvalue()


async def test_openai_request_is_not_stored_and_does_not_spend_output_on_reasoning() -> None:
    payload = await send(picture((64, 64), "PNG"), "image/png")

    assert payload["store"] is False
    assert payload["reasoning_effort"] == "none"
    assert payload["messages"][0]["content"][1]["image_url"]["detail"] == "high"


@pytest.mark.parametrize(
    ("endpoint", "model", "present"),
    [
        (OPENAI, "gpt-4o-mini", {"store"}),
        ("https://vision.example/v1/chat/completions", "gpt-6-luna", set()),
        ("https://api.openai.com.example/v1/chat/completions", "gpt-6-luna", set()),
    ],
)
async def test_openai_options_are_only_sent_where_supported(
    endpoint: str, model: str, present: set[str]
) -> None:
    payload = await send(picture((64, 64), "PNG"), "image/png", endpoint=endpoint, model=model)

    assert {"store", "reasoning_effort"} & set(payload) == present


async def test_ordinary_image_keeps_its_format_and_size() -> None:
    header, data = sent_image(await send(picture((640, 480), "WEBP"), "image/webp"))

    assert header == "data:image/webp;base64"
    with Image.open(BytesIO(data)) as image:
        assert (image.format, image.size) == ("WEBP", (640, 480))


async def test_large_photo_is_reduced_upright() -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # Phone photo: stored sideways, shown rotated by 90 degrees.
    original = picture((4000, 3000), "JPEG", exif=exif)

    header, reduced = sent_image(await send(original, "image/jpeg"))

    assert header == "data:image/jpeg;base64"
    with Image.open(BytesIO(reduced)) as image:
        assert (image.format, image.size) == ("JPEG", (1536, 2048))
        assert not image.getexif()


async def test_large_transparent_image_gets_a_white_background() -> None:
    output = BytesIO()
    Image.new("RGBA", (3000, 100), (0, 0, 0, 0)).save(output, format="PNG")

    _, reduced = sent_image(await send(output.getvalue(), "image/png"))

    with Image.open(BytesIO(reduced)) as image:
        assert min(image.convert("RGB").getpixel((10, 10))) > 250
