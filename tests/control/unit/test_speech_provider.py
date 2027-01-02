"""Registering a speech engine, and trying it from the test lab."""

from __future__ import annotations

import base64
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from media_bridge_control.configuration import ConfigurationError, ConfigurationService
from media_bridge_control.provider_catalog import get_provider_catalog
from media_bridge_control.schemas import (
    ProviderCreate,
    ProviderUpdate,
)
from media_bridge_control.schemas import (
    TestLabPreviewRequest as PreviewRequest,
)
from media_bridge_control.schemas import (
    TestLabRunRequest as RunRequest,
)
from media_bridge_control.test_lab import TestLabError as LabError
from media_bridge_control.test_lab import TestLabService as Service

SPEECH = {
    "openai-speech": "openai-audio-transcriptions",
    "groq-speech": "openai-audio-transcriptions",
    "deepgram-speech": "deepgram-listen",
    "elevenlabs-speech": "elevenlabs-speech-to-text",
    "custom-speech-compatible": "openai-audio-transcriptions",
}


def provider_request(**changes: Any) -> ProviderCreate:
    return ProviderCreate.model_validate(
        {
            "name": "speech",
            "kind": "analysis",
            "catalog_id": "custom-speech-compatible",
            "endpoint": "https://stt.example/v1",
            "secret_ref": {"kind": "db", "identifier": "provider_api_key"},
            **changes,
        }
    )


def preview_request(**changes: Any) -> dict[str, Any]:
    return {
        "user_request": "요약해 줘",
        "media_type": "audio",
        "filename": "meeting.m4a",
        "declared_mime": "audio/x-m4a",
        "media_base64": base64.b64encode(b"synthetic audio").decode(),
        **changes,
    }


def test_catalog_offers_general_speech_engines() -> None:
    entries = {
        entry.provider_id: entry
        for entry in get_provider_catalog("analysis")
        if "audio" in entry.capabilities
    }

    assert {name: entry.protocol for name, entry in entries.items()} == SPEECH
    assert all(entry.capabilities == ("audio",) for entry in entries.values())
    # A company's own engine has no address we could know.
    assert entries["custom-speech-compatible"].default_endpoint is None
    assert entries["openai-speech"].default_model_id == "gpt-transcribe"
    assert {name: entry.max_audio_bytes for name, entry in entries.items()} == {
        "openai-speech": 25_000_000,
        "groq-speech": 25_000_000,
        "deepgram-speech": None,
        "elevenlabs-speech": None,
        "custom-speech-compatible": None,
    }


@pytest.mark.parametrize("catalog_id", SPEECH)
def test_speech_engine_can_be_registered(catalog_id: str) -> None:
    values = ConfigurationService._provider_values(provider_request(catalog_id=catalog_id))

    assert values["protocol"] == SPEECH[catalog_id]
    assert values["capabilities"] == ["audio"]
    assert values["max_audio_seconds"] is None


def test_longest_audio_is_kept_only_for_speech_engines() -> None:
    def stored(**changes: Any) -> Any:
        request = provider_request(max_audio_seconds=600, **changes)
        return ConfigurationService._provider_values(request)["max_audio_seconds"]

    assert stored() == 600
    assert stored(catalog_id="upstage-document-parse") is None
    assert stored(catalog_id="upstage-solar", kind="llm") is None


@pytest.mark.parametrize("seconds", [0, -1, 86_401, 1.5, True, "60"])
def test_longest_audio_has_to_be_a_sensible_number(seconds: Any) -> None:
    with pytest.raises(ValidationError):
        provider_request(max_audio_seconds=seconds)
    with pytest.raises(ValidationError):
        ProviderUpdate.model_validate({"max_audio_seconds": seconds})


def test_only_the_longest_audio_can_be_cleared() -> None:
    assert ProviderUpdate.model_validate({"max_audio_seconds": None}).model_fields_set == {
        "max_audio_seconds"
    }
    with pytest.raises(ValidationError):
        ProviderUpdate.model_validate({"max_audio_seconds": None, "name": None})
    with pytest.raises(ValidationError):
        ProviderUpdate.model_validate({})


@pytest.mark.parametrize(
    "changes",
    [
        {"catalog_id": None, "protocol": "openai-chat-completions", "capabilities": {"audio"}},
        {"catalog_id": None, "protocol": None, "capabilities": {"audio"}},
        {"capabilities": {"audio", "image"}},
        # The gateway picks document and photo engines by catalog entry.
        {
            "catalog_id": "upstage-document-parse",
            "protocol": "openai-audio-transcriptions",
            "capabilities": {"audio"},
        },
        {
            "catalog_id": "openai-vision",
            "protocol": "openai-audio-transcriptions",
            "capabilities": {"audio"},
        },
        {"protocol": "upstage-document-digitization", "capabilities": {"ocr"}},
        {"catalog_id": "deepgram-speech", "protocol": "openai-audio-transcriptions"},
        {"capabilities": {"image"}},
        {
            "catalog_id": None,
            "kind": "llm",
            "protocol": "deepgram-listen",
            "capabilities": {"audio"},
        },
    ],
)
def test_mixed_up_speech_engine_is_rejected(changes: dict[str, Any]) -> None:
    with pytest.raises(ConfigurationError, match="speech_provider_invalid"):
        ConfigurationService._provider_values(provider_request(**changes))


@pytest.mark.parametrize(
    "mime_type",
    ["audio/mpeg", "audio/wav", "audio/x-wav", "audio/mp4", "audio/x-m4a", "audio/webm"],
)
def test_preview_accepts_audio(mime_type: str) -> None:
    request = PreviewRequest.model_validate(preview_request(declared_mime=mime_type))

    assert request.media_type == "audio"


@pytest.mark.parametrize(
    "changes", [{"declared_mime": "image/png"}, {"media_type": "image"}, {"media_type": "pdf"}]
)
def test_preview_rejects_mismatched_audio(changes: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        PreviewRequest.model_validate(preview_request(**changes))


def test_external_test_does_not_offer_audio_yet() -> None:
    with pytest.raises(ValidationError, match="audio"):
        RunRequest.model_validate(
            preview_request(
                gateway_url="https://gateway.example", api_key="synthetic", execute_downstream=True
            )
        )


def engine(**changes: Any) -> Any:
    return SimpleNamespace(
        **{
            "enabled": True,
            "endpoint": "https://stt.example/v1",
            "protocol": "openai-audio-transcriptions",
            "capabilities": ["audio"],
            "model_id": None,
            "max_audio_seconds": None,
            "catalog_id": "custom-speech-compatible",
            "encrypted_api_key": None,
            "secret_ref_kind": "db",
            "secret_ref_identifier": "provider_api_key",
            **changes,
        }
    )


READER = engine(protocol="upstage-document-digitization", capabilities=["ocr", "pdf"])


@pytest.mark.parametrize(
    ("media_type", "expected"), [("audio", "speech"), ("image", "reader"), ("pdf", "reader")]
)
def test_the_engine_in_front_is_chosen_by_what_arrives(media_type: str, expected: str) -> None:
    speech = engine()

    for candidates in ([speech, READER], [READER, speech]):
        chosen = Service._engine_for(media_type, candidates)
        assert chosen is {"speech": speech, "reader": READER}[expected]


@pytest.mark.parametrize(("media_type", "only"), [("audio", READER), ("image", engine())])
def test_no_suitable_engine(media_type: str, only: Any) -> None:
    assert Service._engine_for(media_type, [only, None]) is None


def test_disabled_speech_engine_is_skipped() -> None:
    working = engine()

    assert Service._engine_for("audio", [engine(enabled=False), working]) is working


M4A = b"\0\0\0 ftypM4A synthetic audio"


async def extract(
    provider: Any,
    handler: Any,
    *,
    data: bytes = M4A,
    cleaner: httpx.Response | None = None,
    url: str | None = "http://cleaner:8090",
) -> str:
    unused: Any = None
    service = Service(
        gateway_client=unused, database=unused, security=unused, secret_resolver=unused,
        audio_cleaner_url=url,
    )
    request = PreviewRequest.model_validate(preview_request())

    def route(call: httpx.Request) -> httpx.Response:
        if call.url.host != "cleaner":
            reply: httpx.Response = handler(call)
            return reply
        return cleaner or httpx.Response(
            200, content=b"fLaC only the sound", headers={"X-Audio-Milliseconds": "1500"}
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(route)) as client:
        return await service._extract(
            client, provider, service._provider_key(provider), data, request
        )


@pytest.mark.parametrize(
    ("changes", "options", "code"),
    [
        ({}, {"url": None}, "audio_cleaner_unavailable"),
        ({}, {"url": "ftp://cleaner"}, "audio_cleaner_unavailable"),
        ({}, {"cleaner": httpx.Response(500)}, "audio_cleaner_unavailable"),
        ({}, {"cleaner": httpx.Response(415)}, "unsupported_audio"),
        ({}, {"data": b"%PDF not sound"}, "unsupported_audio"),
        ({"max_audio_seconds": 1}, {}, "audio_too_long"),
    ],
)
async def test_recording_that_cannot_be_cleaned_is_never_sent(
    changes: dict[str, Any], options: dict[str, Any], code: str
) -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"text": "회의록"})

    with pytest.raises(LabError) as caught:
        await extract(engine(**changes), handler, **options)

    assert (caught.value.code, sent) == (code, [])


async def test_keyless_engine_is_called_without_a_key() -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"text": "회의록"})

    assert await extract(engine(), handler) == "회의록"
    assert "authorization" not in sent[0].headers
    # Only the rebuilt sound goes out, never the file that was uploaded.
    assert b"only the sound" in sent[0].content
    assert b"synthetic audio" not in sent[0].content
    # The name of the recording stays here.
    assert b"meeting" not in sent[0].content


async def test_catalog_model_is_used_when_none_was_entered() -> None:
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"text": "회의록"})

    await extract(engine(catalog_id="openai-speech"), handler)

    assert b"gpt-transcribe" in sent[0].content


@pytest.mark.parametrize(
    ("status", "text", "code"),
    [(200, "", "speech_not_detected"), (401, "x", "speech_engine_authentication")],
)
async def test_speech_failure_says_what_went_wrong(status: int, text: str, code: str) -> None:
    with pytest.raises(LabError) as caught:
        await extract(engine(), lambda _request: httpx.Response(status, json={"text": text}))

    assert caught.value.code == code
