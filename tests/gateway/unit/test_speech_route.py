"""The rules that decide which engine hears a recording and who may reuse what it heard."""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from media_bridge.audio_cleaner import AudioCleaner, CleanAudio
from media_bridge.audio_input import AudioPart, audio_format
from media_bridge.backends import BackendStatus
from media_bridge.contracts import (
    Base64Source,
    ExtractImageContextRequest,
    MediaPart,
    PrepareForModelRequest,
)
from media_bridge.gate import ConversionStoppedError, GateFailureError
from media_bridge.speech import SpeechResult
from media_bridge_gateway.speech_route import (
    RoutedSpeechEngine,
    SpeechRequest,
    TranscriptCache,
    current_speech_request,
)

PROVIDER = {"id": "stt", "endpoint": "https://stt.test", "protocol": "p", "model_id": "m"}


class Cleaner:
    async def clean(self, data: bytes, form: str, *, timeout: float, **_: Any) -> CleanAudio:
        assert timeout > 0
        return CleanAudio(b"fLaC" + data, 1500)


class Backend:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def transcribe(self, **call: Any) -> SpeechResult:
        self.calls.append(call)
        return SpeechResult(BackendStatus.SUCCESS, text="네")


def engine(
    backend: Backend, cache: TranscriptCache, *, timeout: float = 30, **changes: Any
) -> RoutedSpeechEngine:
    return RoutedSpeechEngine(
        provider={**PROVIDER, **changes}, backend=backend, cleaner=Cleaner(),  # type: ignore[arg-type]
        cache=cache, timeout_seconds=timeout,
    )


def recording(data: bytes = b"sound") -> AudioPart:
    return AudioPart(format="wav", source=Base64Source(data=base64.b64encode(data).decode()))


async def hear(item: RoutedSpeechEngine, owner: tuple[str, str] | None, data: bytes = b"s") -> str:
    current_speech_request.set(SpeechRequest(asyncio.get_running_loop().time(), owner))
    return await item.transcribe(recording(data), stopped=lambda: False)


async def test_transcript_is_reused_only_by_its_owner_and_engine() -> None:
    backend, cache = Backend(), TranscriptCache(ttl_seconds=60)
    first = engine(backend, cache)
    for _ in range(2):
        await hear(first, ("tenant", "key-a"))
    assert len(backend.calls) == 1
    # A part of a second counts as a whole one.
    assert backend.calls[0]["seconds"] == 2

    await hear(first, ("tenant", "key-b"))
    await hear(first, ("other", "key-a"))
    await hear(engine(backend, cache, endpoint="https://new.test"), ("tenant", "key-a"))
    await hear(engine(backend, cache, model_id="new"), ("tenant", "key-a"))
    await hear(engine(backend, cache, protocol="q"), ("tenant", "key-a"))
    assert len(backend.calls) == 6


async def test_abandoned_recording_is_not_sent_to_the_engine() -> None:
    backend = Backend()
    item = engine(backend, TranscriptCache(ttl_seconds=60))
    with pytest.raises(ConversionStoppedError):
        await item.transcribe(recording(), stopped=lambda: True)
    assert backend.calls == []


async def test_late_engine_is_called_late_even_when_accounting_hides_it() -> None:
    class Late:
        async def transcribe(self, *, deadline: float, **_call: Any) -> SpeechResult:
            await asyncio.sleep(max(0, deadline - asyncio.get_running_loop().time()) + 0.02)
            return SpeechResult(BackendStatus.FAILURE, error_code="accounting_unsettled")

    item = engine(Late(), TranscriptCache(ttl_seconds=60), timeout=0.05)  # type: ignore[arg-type]
    with pytest.raises(GateFailureError) as caught:
        await hear(item, None)
    assert (caught.value.code, caught.value.http_status) == ("speech_timeout", 504)


async def test_transcripts_leave_memory_by_themselves() -> None:
    cache = TranscriptCache(ttl_seconds=0.05)
    cache.put(("a",), "네")
    assert cache.get(("a",)) == "네"
    await asyncio.sleep(0.2)
    assert cache._entries == {} and cache._characters == 0


async def test_dropped_transcript_is_not_held_by_its_timer() -> None:
    cache = TranscriptCache(ttl_seconds=60, max_entries=1)
    cache.put(("a",), "first")
    timer = cache._entries[("a",)][1]
    cache.put(("b",), "second")
    assert timer.cancelled()


async def test_file_larger_than_the_company_accepts_is_not_sent() -> None:
    class Large(Cleaner):
        async def clean(self, data: bytes, form: str, **_options: Any) -> CleanAudio:
            return CleanAudio(b"fLaC" + bytes(25_000_000), 1500)

    backend = Backend()
    item = engine(backend, TranscriptCache(ttl_seconds=60), catalog_id="openai-speech")
    item._cleaner = Large()  # type: ignore[assignment]
    with pytest.raises(GateFailureError) as caught:
        await hear(item, None)
    assert caught.value.code == "audio_too_long"
    assert backend.calls == []


async def test_container_is_told_to_work_longer_than_we_wait() -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, content=b"fLaC", headers={"X-Audio-Milliseconds": "1"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await AudioCleaner("http://cleaner:8090", client).clean(b"x", "wav", timeout=7)
    assert float(sent[0].headers["X-Timeout-Seconds"]) > 7


async def test_cache_stays_within_its_limits() -> None:
    cache = TranscriptCache(ttl_seconds=60, max_entries=2, max_characters=10)
    for name in "abc":
        cache.put((name,), name)
    assert [cache.get((name,)) for name in "abc"] == [None, "b", "c"]
    cache.put(("long",), "x" * 9)
    assert cache.get(("b",)) is None and cache.get(("c",)) == "c"
    cache.put(("huge",), "x" * 11)
    assert cache.get(("huge",)) is None
    assert cache._characters == 10


@pytest.mark.parametrize(
    ("data", "found"),
    [
        (b"RIFF\0\0\0\0WAVE", "wav"), (b"RIFF\0\0\0\0AVI ", None), (b"ID3\x04", "mp3"),
        (b"\xff\xfb\x90\x00", "mp3"), (b"\xff\xf1\x50\x80", None), (b"\0\0\0 ftypM4A ", "m4a"),
        (b"OggS", "ogg"), (b"\x1aE\xdf\xa3", "webm"), (b"fLaC", "flac"), (b"#EXTM3U", None),
        (b"", None), (b"\xff", None),
    ],
)
def test_format_is_read_from_the_content(data: bytes, found: str | None) -> None:
    assert audio_format(data) == found


@pytest.mark.parametrize("model", [PrepareForModelRequest, ExtractImageContextRequest])
def test_published_tools_still_take_images_and_documents_only(model: Any) -> None:
    assert "audio" not in json.dumps(model.model_json_schema()).lower()
    assert MediaPart.model_json_schema()["properties"]["media_type"]["enum"] == ["image", "pdf"]
    with pytest.raises(ValidationError):
        model(content=[recording()], target={"registry_id": "text-model"})
