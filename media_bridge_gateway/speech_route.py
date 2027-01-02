"""Hear the recordings of a request with the speech engine of the model's own route."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
from collections import OrderedDict
from collections.abc import Callable, Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from media_bridge.audio_cleaner import CLEAN_MIME, AudioCleaner, AudioCleanerError
from media_bridge.audio_input import AudioPart
from media_bridge.backends import BackendStatus
from media_bridge.gate import ConversionStoppedError, GateFailureError, SpeechEngine
from media_bridge.speech import SpeechBackend, is_speech_engine
from media_bridge_control.provider_catalog import ProviderCatalogError, get_provider_catalog_entry
from media_bridge_gateway.routing import model_for_target, routing_profile_for


@dataclass(frozen=True, slots=True)
class SpeechRequest:
    """What every recording of one request shares."""

    # When the request began, so all its recordings fit in one time limit.
    started: float
    # Who may reuse the transcript; None when the caller asked us to keep nothing.
    owner: tuple[str, str] | None


current_speech_request: ContextVar[SpeechRequest | None] = ContextVar(
    "current_speech_request", default=None
)

_FAILURES = {
    "speech_not_detected": ("No speech was recognized in the audio.", 400),
    "unsupported_audio": ("The audio could not be read in a supported format.", 400),
    "audio_too_long": ("The audio is longer or larger than the speech engine accepts.", 400),
    "speech_timeout": ("Speech recognition did not finish in time.", 504),
    "speech_failed": ("Speech recognition failed safely.", 502),
}


def _failure(code: str) -> GateFailureError:
    message, status = _FAILURES[code]
    return GateFailureError(code, message, http_status=status)


class TranscriptCache:
    """Keep recent transcripts in memory only, because clients resend whole conversations."""

    def __init__(
        self, *, ttl_seconds: float, max_entries: int = 1_000, max_characters: int = 5_000_000
    ) -> None:
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        self._max_characters = max_characters
        self._entries: OrderedDict[
            tuple[object, ...], tuple[str, asyncio.TimerHandle]
        ] = OrderedDict()
        self._characters = 0

    def get(self, key: tuple[object, ...]) -> str | None:
        entry = self._entries.get(key)
        return None if entry is None else entry[0]

    def put(self, key: tuple[object, ...], text: str) -> None:
        if self._ttl <= 0 or key in self._entries or len(text) > self._max_characters:
            return
        # A timer, so an idle Bridge does not hold on to what was said either.
        timer = asyncio.get_running_loop().call_later(self._ttl, self._remove, key)
        self._entries[key] = (text, timer)
        self._characters += len(text)
        while len(self._entries) > self._max_entries or self._characters > self._max_characters:
            self._remove(next(iter(self._entries)))

    def _remove(self, key: tuple[object, ...]) -> None:
        text, timer = self._entries.pop(key)
        timer.cancel()
        self._characters -= len(text)


class RoutedSpeechEngine:
    def __init__(
        self,
        *,
        provider: Mapping[str, Any],
        backend: SpeechBackend,
        cleaner: AudioCleaner | None,
        cache: TranscriptCache,
        timeout_seconds: float,
    ) -> None:
        self._identity = tuple(
            provider.get(name) for name in ("id", "endpoint", "protocol", "model_id")
        )
        limit = provider.get("max_audio_seconds")
        self._max_milliseconds = limit * 1000 if isinstance(limit, int) else None
        try:
            entry = get_provider_catalog_entry(str(provider.get("catalog_id")))
            self._max_bytes = entry.max_audio_bytes
        except ProviderCatalogError:
            self._max_bytes = None
        self._backend = backend
        self._cleaner = cleaner
        self._cache = cache
        self._timeout = timeout_seconds

    async def transcribe(self, part: AudioPart, *, stopped: Callable[[], bool]) -> str:
        loop = asyncio.get_running_loop()
        request = current_speech_request.get()
        deadline = (request.started if request is not None else loop.time()) + self._timeout

        try:
            data = await asyncio.to_thread(base64.b64decode, part.source.data, validate=True)
        except (binascii.Error, ValueError) as error:
            raise _failure("unsupported_audio") from error
        key: tuple[object, ...] | None = None
        if request is not None and request.owner is not None:
            digest = await asyncio.to_thread(lambda: hashlib.sha256(data).hexdigest())
            key = (*request.owner, *self._identity, self._max_milliseconds, part.format, digest)
            known = self._cache.get(key)
            if known is not None:
                return known

        if self._cleaner is None:
            # Never send the original instead: it can carry a place, a title or a picture.
            raise _failure("speech_failed")
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise _failure("speech_timeout")
        try:
            async with asyncio.timeout_at(deadline):
                clean = await self._cleaner.clean(
                    data, part.format, timeout=remaining, stopped=stopped
                )
        except TimeoutError as error:
            raise _failure("speech_timeout") from error
        except AudioCleanerError as error:
            if stopped():
                raise ConversionStoppedError from error
            code = {"timeout": "speech_timeout", "unsupported_audio": "unsupported_audio"}
            raise _failure(code.get(error.code, "speech_failed")) from error
        if (self._max_milliseconds is not None and clean.milliseconds > self._max_milliseconds) or (
            self._max_bytes is not None and len(clean.data) > self._max_bytes
        ):
            raise _failure("audio_too_long")
        if stopped():
            raise ConversionStoppedError

        result = await self._backend.transcribe(
            data=clean.data,
            mime_type=CLEAN_MIME,
            seconds=-(-clean.milliseconds // 1000),
            deadline=deadline,
        )
        if result.status is BackendStatus.NO_TEXT:
            raise _failure("speech_not_detected")
        if result.status is not BackendStatus.SUCCESS or not result.text:
            if loop.time() >= deadline:
                # Recording the use of a tenant with a limit can replace the engine's own code.
                raise _failure("speech_timeout")
            codes = {"timeout": "speech_timeout", "audio_too_long": "audio_too_long"}
            raise _failure(codes.get(result.error_code or "", "speech_failed"))
        if key is not None:
            self._cache.put(key, result.text)
        return result.text


def speech_engines(
    snapshot: Mapping[str, object],
    *,
    connect: Callable[[Mapping[str, Any]], SpeechBackend],
    cleaner: AudioCleaner | None,
    cache: TranscriptCache,
    timeout_seconds: float,
) -> Callable[[str], SpeechEngine | None]:
    """Look up engines in the published settings, never in another model's route."""

    def engine_for(target_id: str) -> SpeechEngine | None:
        model = model_for_target(snapshot, target_id)
        if model is None:
            return None
        profile = routing_profile_for(model, snapshot.get("routing_profiles"))
        selected = profile.get("analysis_provider_ids") if profile is not None else None
        providers = snapshot.get("providers")
        if (
            profile is None
            or profile.get("enabled") is False
            or not isinstance(selected, list)
            or not isinstance(providers, list)
        ):
            return None
        engines = {
            item.get("id"): item
            for item in providers
            if isinstance(item, Mapping)
            and item.get("enabled") is True
            and is_speech_engine(item.get("capabilities"))
        }
        provider = next((engines[item] for item in selected if item in engines), None)
        if provider is None:
            return None
        try:
            backend = connect(provider)
        except ValueError:
            return None
        return RoutedSpeechEngine(
            provider=provider,
            backend=backend,
            cleaner=cleaner,
            cache=cache,
            timeout_seconds=timeout_seconds,
        )

    return engine_for
