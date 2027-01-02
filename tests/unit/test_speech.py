"""Speech engines placed in front of a text-only model, each with its own protocol."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

from media_bridge.backends import BackendStatus
from media_bridge.speech import (
    DEEPGRAM_PROTOCOL,
    ELEVENLABS_PROTOCOL,
    OPENAI_PROTOCOL,
    SpeechResult,
    SpeechToTextBackend,
)

AUDIO = b"RIFF-synthetic-audio"


async def transcribe(
    protocol: str,
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    endpoint: str = "https://stt.example/v1",
    model: str | None = "engine-model",
    key: str | None = "synthetic-key",
    mime_type: str = "audio/mpeg",
) -> SpeechResult:
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        backend = SpeechToTextBackend(
            protocol=protocol,
            endpoint=endpoint,
            model=model,
            credential_loader=None if key is None else lambda: key,
            client=client,
        )
        return await backend.transcribe(data=AUDIO, mime_type=mime_type)


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://stt.example/v1",
        "https://stt.example/v1/",
        "https://stt.example/v1/audio/transcriptions",
    ],
)
async def test_openai_compatible_engine(endpoint: str) -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"text": " 회의는 세 시입니다. "})

    result = await transcribe(OPENAI_PROTOCOL, handler, endpoint=endpoint)

    assert result == SpeechResult(BackendStatus.SUCCESS, text="회의는 세 시입니다.")
    [request] = sent
    assert str(request.url) == "https://stt.example/v1/audio/transcriptions"
    assert request.headers["authorization"] == "Bearer synthetic-key"
    assert AUDIO in request.content
    assert b'name="model"\r\n\r\nengine-model' in request.content
    # OpenAI works out the format from the file name.
    assert b'filename="audio.mp3"' in request.content


async def test_engine_without_a_key_or_model() -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"text": "안녕하세요"})

    result = await transcribe(OPENAI_PROTOCOL, handler, key=None, model=None)

    assert result.status is BackendStatus.SUCCESS
    assert "authorization" not in sent[0].headers
    assert b'name="model"' not in sent[0].content


async def test_deepgram_engine() -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        channel = {"alternatives": [{"transcript": "안녕하세요"}]}
        return httpx.Response(200, json={"results": {"channels": [channel]}})

    result = await transcribe(
        DEEPGRAM_PROTOCOL, handler, endpoint="https://api.deepgram.com/v1/listen"
    )

    assert result == SpeechResult(BackendStatus.SUCCESS, text="안녕하세요")
    [request] = sent
    assert request.headers["authorization"] == "Token synthetic-key"
    assert request.headers["content-type"] == "audio/mpeg"
    assert request.content == AUDIO
    assert dict(request.url.params) == {"model": "engine-model", "detect_language": "true"}


async def test_elevenlabs_engine() -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"text": "안녕하세요"})

    result = await transcribe(
        ELEVENLABS_PROTOCOL, handler, endpoint="https://api.elevenlabs.io/v1/speech-to-text"
    )

    assert result == SpeechResult(BackendStatus.SUCCESS, text="안녕하세요")
    [request] = sent
    assert request.headers["xi-api-key"] == "synthetic-key"
    assert "authorization" not in request.headers
    assert b'name="model_id"\r\n\r\nengine-model' in request.content


@pytest.mark.parametrize(
    ("status", "code"),
    [(401, "authentication"), (429, "rate_limit"), (413, "upstream_http"), (500, "upstream_http")],
)
async def test_engine_refusal_is_a_failure(status: int, code: str) -> None:
    result = await transcribe(
        OPENAI_PROTOCOL, lambda _request: httpx.Response(status, json={"detail": "private words"})
    )

    assert result == SpeechResult(BackendStatus.FAILURE, error_code=code)


@pytest.mark.parametrize("body", [b"not json", b"[]", b'{"text": 3}', b"{}"])
@pytest.mark.parametrize("protocol", [OPENAI_PROTOCOL, DEEPGRAM_PROTOCOL, ELEVENLABS_PROTOCOL])
async def test_unusable_reply_is_a_failure(protocol: str, body: bytes) -> None:
    result = await transcribe(protocol, lambda _request: httpx.Response(200, content=body))

    assert result == SpeechResult(BackendStatus.FAILURE, error_code="invalid_response")


async def test_silence_is_not_reported_as_speech() -> None:
    result = await transcribe(
        OPENAI_PROTOCOL, lambda _request: httpx.Response(200, json={"text": "  "})
    )

    assert result == SpeechResult(BackendStatus.NO_TEXT)


async def test_timeout_is_a_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    result = await transcribe(OPENAI_PROTOCOL, handler)

    assert result == SpeechResult(BackendStatus.FAILURE, error_code="timeout")


async def test_unsupported_audio_is_not_sent() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("audio must not be sent")

    result = await transcribe(OPENAI_PROTOCOL, handler, mime_type="text/plain")

    assert result == SpeechResult(BackendStatus.FAILURE, error_code="unsupported_audio")


@pytest.mark.parametrize(
    ("protocol", "endpoint"),
    [
        ("unknown", "https://stt.example/v1"),
        (OPENAI_PROTOCOL, "http://stt.example/v1"),
        (OPENAI_PROTOCOL, "https://user:pass@stt.example/v1"),
    ],
)
async def test_unsafe_or_unknown_engine_is_rejected(protocol: str, endpoint: str) -> None:
    with pytest.raises(ValueError):
        await transcribe(protocol, lambda _request: httpx.Response(200), endpoint=endpoint)
