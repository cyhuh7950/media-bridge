"""Interop v2 accepts the image inputs that chat clients actually send."""

from __future__ import annotations

import base64
import hashlib
import os
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from media_bridge.backends import BackendStatus, OcrResult
from tests.gateway.integration.test_mcp_v2_prepare import call_prepare, v2_request


class SequenceOcr:
    """Names each image by its position so placement can be asserted."""

    def __init__(self, *, fail_at: int | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.fail_at = fail_at

    async def extract(self, **kwargs: Any) -> OcrResult:
        self.calls.append(kwargs)
        if len(self.calls) == self.fail_at:
            return OcrResult(BackendStatus.FAILURE, error_code="timeout")
        return OcrResult(BackendStatus.SUCCESS, text=f"TEXT-{len(self.calls)}")


def image_bytes(image_format: str, color: str = "blue") -> bytes:
    output = BytesIO()
    Image.new("RGB", (8, 8), color=color).save(output, format=image_format)
    return output.getvalue()


def asset(data: bytes) -> dict[str, Any]:
    return {
        "inline_base64": base64.b64encode(data).decode(),
        "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
        "media_type_hint": "image",
    }


def prepare(tmp_path: Path, ocr: SequenceOcr, **request: Any) -> dict[str, Any]:
    return call_prepare(tmp_path, v2_request(**request), ocr=ocr, analysis_route=True)


@pytest.mark.parametrize(
    ("image_format", "sent_as"),
    [
        ("PNG", "image/png"),
        ("JPEG", "image/jpeg"),
        ("WEBP", "image/webp"),
        # The OCR provider does not read GIF, so its first frame is sent as PNG.
        ("GIF", "image/png"),
    ],
)
def test_chat_image_formats_are_prepared(
    tmp_path: Path, image_format: str, sent_as: str
) -> None:
    ocr = SequenceOcr()
    original = asset(image_bytes(image_format))

    result = prepare(tmp_path, ocr, assets=[original])

    assert result["status"] == "PREPARED"
    assert result["asset_digests"] == [original["digest"]]
    assert [call["mime_type"] for call in ocr.calls] == [sent_as]
    with Image.open(BytesIO(ocr.calls[0]["data"])) as sent:
        assert Image.MIME[sent.format or ""] == sent_as


def test_malformed_image_is_not_sent(tmp_path: Path) -> None:
    ocr = SequenceOcr()

    result = prepare(tmp_path, ocr, assets=[asset(b"\xff\xd8\xff" + b"0" * 32)])

    assert result["status"] == "FAILED"
    assert ocr.calls == []


def test_large_photo_is_prepared(tmp_path: Path) -> None:
    ocr = SequenceOcr()
    output = BytesIO()
    Image.frombytes("RGB", (1500, 1500), os.urandom(1500 * 1500 * 3)).save(output, format="PNG")
    photo = output.getvalue()
    assert len(photo) > 6 * 1024 * 1024

    result = prepare(
        tmp_path, ocr, assets=[asset(photo)], policy={"max_asset_bytes": 20_000_000}
    )

    assert result["status"] == "PREPARED"
    assert ocr.calls[0]["data"] == photo


def test_images_replace_their_own_placeholders_across_history(tmp_path: Path) -> None:
    images = [asset(image_bytes("PNG", color)) for color in ("red", "green", "blue")]
    messages = [
        {"role": "user", "content": "￼"},
        {"role": "assistant", "content": "Seen"},
        {"role": "user", "content": "Compare ￼ with ￼ now"},
    ]

    result = prepare(tmp_path, SequenceOcr(), assets=images, messages=messages)

    assert result["status"] == "PREPARED"
    assert [message["content"] for message in result["sanitized_messages"]] == [
        "[Image 1 text]\nTEXT-1",
        "Seen",
        "Compare\n\n[Image 2 text]\nTEXT-2\n\nwith\n\n[Image 3 text]\nTEXT-3\n\nnow",
    ]
    assert result["asset_digests"] == [image["digest"] for image in images]
    assert result["media_types"] == ["image"] * 3
    assert [t["input_digest"] for t in result["transformations"]] == result["asset_digests"]


def test_images_without_placeholders_follow_the_last_user_message(tmp_path: Path) -> None:
    images = [asset(image_bytes("PNG", color)) for color in ("red", "green")]
    messages = [
        {"role": "user", "content": "Earlier"},
        {"role": "user", "content": "Compare these"},
    ]

    result = prepare(tmp_path, SequenceOcr(), assets=images, messages=messages)

    assert [message["content"] for message in result["sanitized_messages"]] == [
        "Earlier",
        "Compare these\n\n[Image 1 text]\nTEXT-1\n\n[Image 2 text]\nTEXT-2",
    ]


def test_one_failed_image_stops_the_whole_request(tmp_path: Path) -> None:
    ocr = SequenceOcr(fail_at=2)
    images = [asset(image_bytes("PNG", color)) for color in ("red", "green", "blue")]

    result = prepare(tmp_path, ocr, assets=images)

    assert (result["status"], result["error"]["code"]) == ("FAILED", "OCR_FAILED")
    assert result["sanitized_messages"] == []
    assert len(ocr.calls) == 2


def test_any_invalid_image_blocks_before_the_first_call(tmp_path: Path) -> None:
    ocr = SequenceOcr()
    broken = {**asset(image_bytes("PNG")), "digest": "sha256:" + "0" * 64}

    result = prepare(tmp_path, ocr, assets=[asset(image_bytes("PNG")), broken])

    assert result["status"] == "BLOCKED"
    assert ocr.calls == []
