"""Recordings inside a model request. The published media contract stays images and PDFs."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from media_bridge.contracts import (
    Base64Source,
    MediaPart,
    PrepareForModelRequest,
    StrictModel,
    TextPart,
)

AudioFormat = Literal["wav", "mp3", "m4a", "ogg", "webm", "flac"]


class AudioPart(StrictModel):
    type: Literal["audio"] = "audio"
    format: AudioFormat
    source: Base64Source


InputPart = TextPart | MediaPart | AudioPart


class ModelInputRequest(PrepareForModelRequest):
    """A request that carries recordings; only the two conversation APIs build one."""

    content: Annotated[  # type: ignore[assignment]
        list[Annotated[InputPart, Field(discriminator="type")]],
        Field(min_length=1, max_length=32),
    ]


def audio_format(data: bytes) -> AudioFormat | None:
    """Name the format from the first bytes; what a caller declares may be wrong."""

    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[4:8] == b"ftyp":
        return "m4a"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    if data[:4] == b"fLaC":
        return "flac"
    # A raw AAC stream starts alike but leaves the two layer bits empty.
    if data[:3] == b"ID3" or (
        len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0 and data[1] & 0x06
    ):
        return "mp3"
    return None


def contains_audio_reference(value: object) -> bool:
    if isinstance(value, str):
        return value[:11].lower() == "data:audio/"
    if isinstance(value, list):
        return any(contains_audio_reference(item) for item in value)
    if not isinstance(value, dict):
        return False
    url, recording = value.get("audio_url"), value.get("input_audio")
    if isinstance(url, dict):
        url = url.get("url")
    # Tools and schemas may describe a field of this name; only its value is a recording.
    return (
        value.get("type") == "input_audio"
        or (isinstance(url, str) and bool(url))
        or (isinstance(recording, dict) and isinstance(recording.get("data"), str))
        or any(contains_audio_reference(child) for child in value.values())
    )
