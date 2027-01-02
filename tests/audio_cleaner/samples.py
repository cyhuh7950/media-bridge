from __future__ import annotations

import io
import math
import struct

import av  # type: ignore[import-not-found,unused-ignore]

RATE = 48000
CODECS = {
    "wav": ("wav", "pcm_s16le", "s16"),
    "mp3": ("mp3", "libmp3lame", "s16p"),
    "m4a": ("mp4", "aac", "fltp"),
    "ogg": ("ogg", "libopus", "s16"),
    "webm": ("webm", "libopus", "s16"),
    "flac": ("flac", "flac", "s16"),
}
TITLE = "PRIVATETITLE"
LOCATION = "+37.5665+126.9780/"
COVER = b"\x89PNG\r\n\x1a\nPRIVATECOVER"


def make(
    name: str,
    seconds: float = 2.0,
    *,
    silent: bool = False,
    rate: int = RATE,
    private: bool = False,
    options: dict[str, str] | None = None,
) -> bytes:
    container, codec, sample_format = CODECS[name]
    total = int(seconds * rate)
    level = 0 if silent else 9000
    tone = [int(level * math.sin(i * 2 * math.pi * 440 / rate)) for i in range(rate)]
    second = struct.pack(f"<{rate * 2}h", *(value for value in tone for _ in range(2)))
    target = io.BytesIO()
    with av.open(target, "w", format=container, options=options or {}) as output:
        if private:
            output.metadata.update(title=TITLE, location=LOCATION, comment=TITLE)
        stream = output.add_stream(codec, rate=rate)
        assert isinstance(stream, av.AudioStream)
        stream.codec_context.layout = "stereo"
        stream.codec_context.format = sample_format
        converter = av.AudioResampler(sample_format, "stereo", rate)
        for start in range(0, total, rate):
            count = min(rate, total - start)
            frame = av.AudioFrame("s16", "stereo", count)
            frame.sample_rate = rate
            frame.pts = start
            frame.planes[0].update(second[: count * 4])
            for converted in converter.resample(frame):
                output.mux(stream.encode(converted))
        output.mux(stream.encode(None))
    return target.getvalue()


def with_mp3_cover(data: bytes) -> bytes:
    """Put an ID3 tag with a title and a picture in front of the sound."""

    def frame(name: bytes, body: bytes) -> bytes:
        return name + struct.pack(">I", len(body)) + b"\0\0" + body

    tag = frame(b"TIT2", b"\0" + TITLE.encode()) + frame(
        b"APIC", b"\0image/png\0\x03\0" + COVER
    )
    size = bytes((len(tag) >> shift) & 0x7F for shift in (21, 14, 7, 0))
    return b"ID3\x03\0\0" + size + tag + data


def with_flac_cover(data: bytes) -> bytes:
    """Put a picture block behind STREAMINFO, which is always the first 42 bytes."""
    mime = b"image/png"
    picture = (
        struct.pack(">II", 3, len(mime)) + mime + struct.pack(">IIIII", 0, 1, 1, 24, 0)
        + struct.pack(">I", len(COVER)) + COVER
    )
    return data[:42] + b"\x06" + len(picture).to_bytes(3, "big") + picture + data[42:]


def probe(data: bytes) -> tuple[str, int, int, str, float, dict[str, str]]:
    """Return codec, rate, channels, sample format, header seconds and metadata."""
    with av.open(io.BytesIO(data), format="flac") as source:
        stream = source.streams.audio[0]
        context = stream.codec_context
        assert context.format is not None
        assert len(source.streams) == 1
        assert stream.duration is not None
        assert stream.time_base is not None
        return (
            context.name,
            context.sample_rate,
            context.channels,
            context.format.name,
            float(stream.duration * stream.time_base),
            {**source.metadata, **stream.metadata},
        )
