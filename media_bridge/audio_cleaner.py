"""Client of the isolated container that rebuilds recordings before they leave the Bridge."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from media_bridge.audio_input import AudioFormat

CLEAN_MIME = "audio/flac"
_BUSY_WAIT_SECONDS = 0.3


class AudioCleanerError(RuntimeError):
    """``code`` is unsupported_audio, timeout or unavailable."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class CleanAudio:
    data: bytes
    milliseconds: int


class AudioCleaner:
    def __init__(self, url: str, client: httpx.AsyncClient) -> None:
        parsed = urlsplit(url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("audio cleaner address is invalid")
        self._url = f"{url.rstrip('/')}/clean"
        self._client = client

    async def clean(
        self,
        data: bytes,
        form: AudioFormat,
        *,
        timeout: float,
        stopped: Callable[[], bool] = lambda: False,
    ) -> CleanAudio:
        """Return only the sound, as 16 kHz mono FLAC, and its measured length."""

        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        # The container works on a few recordings at a time and says so; wait for a turn.
        while (response := await self._ask(data, form, deadline - loop.time())).status_code == 503:
            if stopped():
                raise AudioCleanerError("unavailable")
            await asyncio.sleep(_BUSY_WAIT_SECONDS)
        if response.status_code in {413, 415}:
            raise AudioCleanerError("unsupported_audio")
        length = response.headers.get("X-Audio-Milliseconds", "")
        if (
            response.status_code != 200
            or not response.content.startswith(b"fLaC")
            or not length.isascii()
            or not length.isdigit()
            or int(length) < 1
        ):
            raise AudioCleanerError("unavailable")
        return CleanAudio(response.content, int(length))

    async def _ask(self, data: bytes, form: AudioFormat, timeout: float) -> httpx.Response:
        if timeout <= 0:
            raise AudioCleanerError("timeout")
        try:
            return await self._client.post(
                self._url,
                params={"format": form},
                content=data,
                headers={
                    "Content-Type": "application/octet-stream",
                    # A second more than we wait: a late answer is then always our timeout,
                    # never mistaken for a recording the container refused.
                    "X-Timeout-Seconds": f"{timeout + 1:.1f}",
                },
                timeout=timeout,
            )
        except httpx.TimeoutException as error:
            raise AudioCleanerError("timeout") from error
        except httpx.HTTPError as error:
            raise AudioCleanerError("unavailable") from error
