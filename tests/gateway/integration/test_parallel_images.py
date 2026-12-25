"""Several images are converted at once, without changing order, cost or failure rules."""

from __future__ import annotations

import asyncio
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from media_bridge import backends
from media_bridge.backends import BackendStatus, OcrResult, VisionResult, image_without_metadata
from media_bridge.pdf_pipeline import PdfiumPageRenderer, pdfium
from tests.gateway.integration.test_history_images import conversation, sent_turns
from tests.gateway.integration.test_image_input_limits import asset, image_bytes, prepare
from tests.gateway.integration.test_responses_transaction import _pdf, _subject, _transaction


def numbered(body: dict[str, Any]) -> dict[str, Any]:
    """Give each image its place in the conversation as its color, for SlowOcr to read."""
    number = 0
    for message in body["input"]:
        for index, part in enumerate(message["content"]):
            if part["type"] == "input_image":
                number += 1
                data = asset(image_bytes("PNG", f"#0000{number:02x}"))["inline_base64"]
                url = f"data:image/png;base64,{data}"
                message["content"][index] = {**part, "image_url": url}
    return body


class SlowOcr:
    """Later calls finish sooner, so results arrive in the opposite order."""

    def __init__(self, *, fail_at: int | None = None, held: bool = False) -> None:
        self.started = self.finished = self.running = self.peak = 0
        self.fail_at = fail_at
        self.answers = asyncio.Event()
        if not held:
            self.answers.set()

    async def extract(self, *, data: bytes, **_kwargs: Any) -> OcrResult:
        self.started += 1
        number = self.started
        self.running += 1
        self.peak = max(self.peak, self.running)
        await self.answers.wait()
        await self.four_started()
        await asyncio.sleep(0.01 if number == self.fail_at else 0.05 - 0.005 * (number % 4))
        self.running -= 1
        self.finished += 1
        if number == self.fail_at:
            return OcrResult(BackendStatus.FAILURE, error_code="timeout")
        with Image.open(BytesIO(data)) as image:
            color = image.convert("RGB").getpixel((0, 0))
        return OcrResult(BackendStatus.SUCCESS, text=f"TEXT-{color[2]}.")

    async def four_started(self) -> None:
        async with asyncio.timeout(10):
            while self.started < 4:
                await asyncio.sleep(0.001)


class CountingVision:
    def __init__(self) -> None:
        self.calls = 0

    async def describe(self, **_kwargs: Any) -> VisionResult:
        self.calls += 1
        return VisionResult(BackendStatus.SUCCESS, description="A sky")


@pytest.mark.asyncio
async def test_images_of_one_message_run_four_at_a_time_in_order(tmp_path: Path) -> None:
    ocr = SlowOcr()
    transaction, downstream = _transaction(tmp_path, ocr=ocr)

    result = await transaction.invoke(
        numbered(conversation("/v1/responses", [("user", "Compare", 9)])), subject=_subject()
    )

    assert result.status == "completed", result.error
    assert (ocr.peak, ocr.finished) == (4, 9)
    text = sent_turns(downstream.requests[0].payload)[0][1]
    positions = [text.index(f"[Media {n} OCR]\nTEXT-{n}.") for n in range(1, 10)]
    assert positions == sorted(positions)


@pytest.mark.asyncio
async def test_images_of_different_turns_share_the_four_places(tmp_path: Path) -> None:
    ocr = SlowOcr()
    transaction, downstream = _transaction(tmp_path, ocr=ocr)
    turns = [("user", f"Turn {n}", 1 + n % 2) for n in range(6)] + [("user", "Next", 0)]

    result = await transaction.invoke(
        numbered(conversation("/v1/responses", turns)), subject=_subject()
    )

    assert result.status == "completed", result.error
    assert (ocr.peak, ocr.finished) == (4, 9)
    sent = [text for _, text in sent_turns(downstream.requests[0].payload)]
    numbers = [int(piece.split(".")[0]) for text in sent for piece in text.split("TEXT-")[1:]]
    assert numbers == list(range(1, 10))
    assert [text.count("OCR]") for text in sent] == [1, 2, 1, 2, 1, 2, 0]


@pytest.mark.asyncio
@pytest.mark.parametrize("turns", [[("user", "Now", 9)], [("user", "One", 9), ("user", "Go", 0)]])
async def test_failure_starts_nothing_new_and_lets_sent_calls_finish(
    tmp_path: Path, turns: list[tuple[str, str, int]]
) -> None:
    # A call cut off after sending would leave its cost unsettled for good.
    ocr, vision = SlowOcr(fail_at=2), CountingVision()
    transaction, downstream = _transaction(tmp_path, ocr=ocr, vision=vision)

    result = await transaction.invoke(conversation("/v1/responses", turns), subject=_subject())

    assert result.error is not None and result.error.code == "ocr_failed"
    assert (ocr.started, ocr.finished, vision.calls) == (4, 4, 0)
    assert downstream.requests == []


def test_v2_images_run_together_and_keep_their_places(tmp_path: Path) -> None:
    ocr: Any = SlowOcr()
    images = [asset(image_bytes("PNG", f"#0000{n:02x}")) for n in range(1, 9)]

    result = prepare(
        tmp_path,
        ocr,
        assets=images,
        policy={"max_assets": 8},
        messages=[{"role": "user", "content": "\ufffc" * 8}],
    )

    assert result["status"] == "PREPARED"
    assert (ocr.peak, ocr.finished) == (4, 8)
    assert result["asset_digests"] == [image["digest"] for image in images]
    text = result["sanitized_messages"][0]["content"]
    positions = [text.index(f"[Image {n} text]\nTEXT-{n}.") for n in range(1, 9)]
    assert positions == sorted(positions)


class Overlap:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.running = self.peak = 0

    @contextmanager
    def measure(self) -> Iterator[None]:
        with self.lock:
            self.running += 1
            self.peak = max(self.peak, self.running)
        time.sleep(0.03)
        try:
            yield
        finally:
            with self.lock:
                self.running -= 1


@pytest.mark.asyncio
async def test_large_images_are_opened_two_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    # An opened photo takes far more memory than its file.
    overlap, original = Overlap(), backends._without_metadata

    def measured(image: Any) -> tuple[bytes, str]:
        with overlap.measure():
            return original(image)

    monkeypatch.setattr(backends, "_without_metadata", measured)
    data = image_bytes("PNG")
    await asyncio.gather(*[asyncio.to_thread(image_without_metadata, data) for _ in range(6)])

    assert overlap.peak == 2


@pytest.mark.asyncio
async def test_pdf_library_is_never_used_by_two_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    overlap, original = Overlap(), pdfium.PdfDocument

    def measured(data: bytes) -> Any:
        with overlap.measure():
            return original(data)

    monkeypatch.setattr(pdfium, "PdfDocument", measured)
    renderers = [PdfiumPageRenderer() for _ in range(4)]
    pages = await asyncio.gather(*[asyncio.to_thread(r.render, _pdf()) for r in renderers])

    assert overlap.peak == 1
    assert [len(rendered) for rendered in pages] == [1] * 4


@pytest.mark.asyncio
async def test_cancelled_conversion_finishes_sent_calls_and_removes_its_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media"
    media.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(media))
    # Held answers keep a slow computer from finishing a call before the cancellation.
    ocr, vision = SlowOcr(held=True), CountingVision()
    transaction, downstream = _transaction(tmp_path, ocr=ocr, vision=vision)
    running = asyncio.create_task(
        transaction.invoke(conversation("/v1/responses", [("user", "Now", 9)]), subject=_subject())
    )
    await ocr.four_started()
    assert len(list(media.iterdir())) == 4

    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    ocr.answers.set()
    await asyncio.sleep(0.2)

    assert (ocr.started, ocr.finished, vision.calls) == (4, 4, 0)
    assert list(media.iterdir()) == []
    assert downstream.requests == []
