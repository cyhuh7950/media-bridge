"""Image description through the Anthropic Messages API."""

from __future__ import annotations

import base64
import json
import os
from io import BytesIO
from typing import Any

import httpx
import pytest
from PIL import Image

from media_bridge.backends import (
    AnthropicVisionBackend,
    BackendStatus,
    VisionResult,
    vision_output_limit,
)

ENDPOINT = "https://api.anthropic.com/v1/messages"
DESCRIBED = {
    "id": "msg_1",
    "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": " A blue sky "}],
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 42, "output_tokens": 9},
}


def picture(size: tuple[int, int] = (64, 64)) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, "blue").save(output, format="PNG")
    return output.getvalue()


async def describe(
    response: httpx.Response,
    *,
    data: bytes | None = None,
    mime_type: str = "image/png",
    model: str = "claude-haiku-5-5",
) -> tuple[VisionResult, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return response

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        backend = AnthropicVisionBackend(
            endpoint=ENDPOINT,
            model=model,
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=client,
        )
        result = await backend.describe(
            data=picture() if data is None else data, mime_type=mime_type, profile="generic"
        )
    return result, requests


async def test_image_is_described_and_usage_is_measured() -> None:
    original = picture()

    result, requests = await describe(
        httpx.Response(200, json=DESCRIBED, headers={"request-id": "req_1"}), data=original
    )

    assert (result.status, result.description) == (BackendStatus.SUCCESS, "A blue sky")
    assert result.evidence is not None
    assert result.evidence.metrics == {"input_tokens": 42, "output_tokens": 9}
    assert result.evidence.usage_status == "MEASURED"
    assert result.evidence.request_digest and result.evidence.response_digest
    [request] = requests
    assert str(request.url) == ENDPOINT
    assert request.headers["x-api-key"] == "synthetic"
    assert request.headers["anthropic-version"] == "2023-06-01"
    assert "authorization" not in request.headers
    payload: dict[str, Any] = json.loads(request.content)
    image, text = payload["messages"][0]["content"]
    source = image["source"]
    assert (source["type"], source["media_type"]) == ("base64", "image/png")
    with Image.open(BytesIO(base64.b64decode(source["data"]))) as sent:
        assert (sent.format, sent.size) == ("PNG", (64, 64))
        assert sent.tobytes() == Image.open(BytesIO(original)).tobytes()
    assert text["type"] == "text"
    assert payload["max_tokens"] == 1024


async def test_quoted_output_limit_is_not_spent_on_thinking() -> None:
    token = vision_output_limit.set(300)
    try:
        _, requests = await describe(httpx.Response(200, json=DESCRIBED))
    finally:
        vision_output_limit.reset(token)

    payload = json.loads(requests[0].content)
    assert payload["max_tokens"] == 300
    assert payload["thinking"] == {"type": "disabled"}


async def test_models_that_reject_disabled_thinking_do_not_receive_it() -> None:
    _, requests = await describe(httpx.Response(200, json=DESCRIBED), model="claude-opus-5-6")

    assert "thinking" not in json.loads(requests[0].content)


async def test_large_photo_stays_under_the_encoded_size_limit() -> None:
    # Random colours cannot be compressed, so no lossless format fits the limit.
    noise = Image.frombytes("RGB", (2000, 2000), os.urandom(2000 * 2000 * 3))
    output = BytesIO()
    noise.save(output, format="PNG", compress_level=0)
    assert len(output.getvalue()) > 7_500_000

    _, requests = await describe(httpx.Response(200, json=DESCRIBED), data=output.getvalue())

    source = json.loads(requests[0].content)["messages"][0]["content"][0]["source"]
    assert source["media_type"] == "image/jpeg"
    assert len(source["data"]) < 10_000_000


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (httpx.Response(200, json={**DESCRIBED, "stop_reason": "refusal"}), "refusal"),
        (httpx.Response(200, json={**DESCRIBED, "content": []}), "invalid_response"),
        (httpx.Response(200, text="not json"), "invalid_response"),
        (httpx.Response(401, json={"type": "error"}), "authentication"),
        (httpx.Response(429, json={"type": "error"}), "rate_limit"),
        (httpx.Response(529, json={"type": "error"}), "upstream_http"),
    ],
)
async def test_failures_are_reported(response: httpx.Response, code: str) -> None:
    result, _ = await describe(response)

    assert (result.status, result.error_code) == (BackendStatus.FAILURE, code)
    assert result.description is None
    assert result.evidence is not None


async def test_unsupported_media_is_not_sent() -> None:
    result, requests = await describe(
        httpx.Response(200, json=DESCRIBED), mime_type="application/pdf"
    )

    assert result.error_code == "unsupported_media"
    assert requests == []
