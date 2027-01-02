"""Speech-to-text engines that can stand in front of a text-only model."""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from media_bridge.backends import (
    BackendStatus,
    SecretConfigurationError,
    _failure_code,
    _validate_endpoint,
    read_credential,
)

# The same contract is served by OpenAI, Groq and most engines a company hosts itself.
OPENAI_PROTOCOL = "openai-audio-transcriptions"
DEEPGRAM_PROTOCOL = "deepgram-listen"
ELEVENLABS_PROTOCOL = "elevenlabs-speech-to-text"
SPEECH_PROTOCOLS = frozenset({OPENAI_PROTOCOL, DEEPGRAM_PROTOCOL, ELEVENLABS_PROTOCOL})

# Browsers name the same format differently. Engines read the format from the extension.
AUDIO_EXTENSIONS = {
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/vnd.wave": "wav",
    "audio/mp4": "m4a",
    "audio/m4a": "m4a",
    "audio/x-m4a": "m4a",
    "audio/ogg": "ogg",
    "audio/webm": "webm",
    "audio/flac": "flac",
    "audio/x-flac": "flac",
}


def is_speech_engine(capabilities: object) -> bool:
    """Tell speech engines apart from the engines that read images and documents."""

    return isinstance(capabilities, Collection) and "audio" in capabilities


@dataclass(frozen=True, slots=True)
class SpeechResult:
    status: BackendStatus
    text: str | None = None
    error_code: str | None = None


class SpeechToTextBackend:
    """Call one registered engine and return only what was said."""

    def __init__(
        self,
        *,
        protocol: str,
        endpoint: str,
        model: str | None,
        credential_loader: Callable[[], str] | None,
        client: httpx.AsyncClient,
    ) -> None:
        if protocol not in SPEECH_PROTOCOLS:
            raise ValueError("speech protocol is not supported")
        _validate_endpoint(endpoint)
        suffix = "/audio/transcriptions"
        endpoint = endpoint.rstrip("/")
        if protocol == OPENAI_PROTOCOL and not urlsplit(endpoint).path.endswith(suffix):
            endpoint += suffix
        self._protocol = protocol
        self._endpoint = endpoint
        self._model = model
        self._credential_loader = credential_loader
        self._client = client

    async def transcribe(self, *, data: bytes, mime_type: str) -> SpeechResult:
        extension = AUDIO_EXTENSIONS.get(mime_type)
        if extension is None:
            return SpeechResult(BackendStatus.FAILURE, error_code="unsupported_audio")
        try:
            # Engines inside a company often need no key.
            key = (
                None
                if self._credential_loader is None
                else await read_credential(self._credential_loader)
            )
            response = await self._client.send(
                self._request(data, mime_type, f"audio.{extension}", key)
            )
            if not response.is_success:
                return SpeechResult(BackendStatus.FAILURE, error_code=_failure_code(response))
            text = self._text(response.json())
        except (SecretConfigurationError, ValueError, KeyError, IndexError, TypeError) as error:
            code = (
                "configuration"
                if isinstance(error, SecretConfigurationError)
                else "invalid_response"
            )
            return SpeechResult(BackendStatus.FAILURE, error_code=code)
        except httpx.TimeoutException:
            return SpeechResult(BackendStatus.FAILURE, error_code="timeout")
        except httpx.HTTPError:
            return SpeechResult(BackendStatus.FAILURE, error_code="network")
        if not text:
            return SpeechResult(BackendStatus.NO_TEXT)
        return SpeechResult(BackendStatus.SUCCESS, text=text)

    def _request(
        self, data: bytes, mime_type: str, filename: str, key: str | None
    ) -> httpx.Request:
        if self._protocol == DEEPGRAM_PROTOCOL:
            params = {"detect_language": "true"}
            if self._model:
                params["model"] = self._model
            headers = {"Content-Type": mime_type}
            if key is not None:
                headers["Authorization"] = f"Token {key}"
            return self._client.build_request(
                "POST", self._endpoint, params=params, headers=headers, content=data
            )
        elevenlabs = self._protocol == ELEVENLABS_PROTOCOL
        headers = {}
        if key is not None:
            headers = {"xi-api-key": key} if elevenlabs else {"Authorization": f"Bearer {key}"}
        form = {("model_id" if elevenlabs else "model"): self._model} if self._model else {}
        return self._client.build_request(
            "POST",
            self._endpoint,
            headers=headers,
            data=form,
            files={"file": (filename, data, mime_type)},
        )

    def _text(self, body: object) -> str:
        if not isinstance(body, dict):
            raise TypeError("speech reply is not an object")
        text = (
            body["results"]["channels"][0]["alternatives"][0]["transcript"]
            if self._protocol == DEEPGRAM_PROTOCOL
            else body["text"]
        )
        if not isinstance(text, str):
            raise TypeError("speech reply has no text")
        return text.strip()
