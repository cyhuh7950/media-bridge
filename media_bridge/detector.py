"""Structural media detection for normalized request content."""

from collections.abc import Sequence
from dataclasses import dataclass

from media_bridge.audio_input import AudioPart, InputPart
from media_bridge.contracts import MediaPart


@dataclass(frozen=True, slots=True)
class MediaDetection:
    media_count: int
    modalities: frozenset[str]

    @property
    def contains_image(self) -> bool:
        return "image" in self.modalities

    @property
    def contains_pdf(self) -> bool:
        return "pdf" in self.modalities


def detect_media(content: Sequence[InputPart]) -> MediaDetection:
    kinds = [
        "audio" if isinstance(part, AudioPart) else part.media_type
        for part in content
        if isinstance(part, MediaPart | AudioPart)
    ]
    return MediaDetection(media_count=len(kinds), modalities=frozenset(kinds))
