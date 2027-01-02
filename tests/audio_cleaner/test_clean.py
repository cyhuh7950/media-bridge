"""Real files through the real server and child."""

from __future__ import annotations

import io
import json
import os
import struct
from collections.abc import Iterator

import pytest

# PyAV lives only in the container image. Set this variable where it is meant to be installed.
if os.environ.get("MEDIA_BRIDGE_REQUIRE_PYAV") != "1":
    pytest.importorskip("av")

from tests.audio_cleaner import samples
from tests.audio_cleaner.support import Reply, running, send

FORMATS = tuple(samples.CODECS)


@pytest.fixture(scope="module")
def port() -> Iterator[int]:
    with running() as value:
        yield value


def clean(port: int, name: str, data: bytes) -> Reply:
    return send(port, data, path=f"/clean?format={name}")


def refused(reply: Reply) -> tuple[int, str]:
    return reply.status, json.loads(reply.body)["error"]


def milliseconds(reply: Reply) -> int:
    assert reply.status == 200, reply.body
    return int(reply.headers["X-Audio-Milliseconds"])


@pytest.mark.parametrize("name", FORMATS)
def test_every_format_becomes_16_khz_mono_flac(port: int, name: str) -> None:
    reply = clean(port, name, samples.make(name, 2.3))
    assert abs(milliseconds(reply) - 2300) <= 30
    codec, rate, channels, sample_format, seconds, _ = samples.probe(reply.body)
    assert (codec, rate, channels, sample_format) == ("flac", 16000, 1, "s16")
    assert abs(seconds * 1000 - milliseconds(reply)) <= 1


@pytest.mark.parametrize("name", FORMATS)
def test_title_location_and_cover_are_removed(port: int, name: str) -> None:
    data = samples.make(name, 1.0, private=True)
    if name == "mp3":
        data = samples.with_mp3_cover(data)
    if name == "flac":
        data = samples.with_flac_cover(data)
    assert samples.TITLE.encode() in data
    if name in {"mp3", "flac"}:
        assert samples.COVER in data
    reply = clean(port, name, data)
    assert milliseconds(reply) > 900
    assert b"PRIVATE" not in reply.body
    assert b"37.5665" not in reply.body
    assert set(samples.probe(reply.body)[5]) <= {"encoder"}


def _duration_offset(data: bytearray) -> int:
    offset = data.index(b"\x44\x89\x88")
    assert offset < 1000
    return offset


def test_webm_header_length_is_not_trusted(port: int) -> None:
    data = bytearray(samples.make("webm", 3.0))
    offset = _duration_offset(data)
    data[offset + 3 : offset + 11] = struct.pack(">d", 1000.0)
    assert abs(milliseconds(clean(port, "webm", bytes(data))) - 3000) <= 30


def test_webm_without_a_length(port: int) -> None:
    data = bytearray(samples.make("webm", 3.0))
    offset = _duration_offset(data)
    data[offset : offset + 11] = b"\xec\x89" + bytes(9)
    assert abs(milliseconds(clean(port, "webm", bytes(data))) - 3000) <= 30


def test_silence_is_valid_sound(port: int) -> None:
    assert milliseconds(clean(port, "flac", samples.make("flac", 2.0, silent=True))) == 2000


def test_wav_written_as_a_stream_has_no_known_length(port: int) -> None:
    data = bytearray(samples.make("wav", 1.0))
    offset = data.index(b"data") + 4
    for unknown in (0xFFFFFFFF, 0x7FFFFFFF, 0):
        data[offset : offset + 4] = struct.pack("<I", unknown)
        assert milliseconds(clean(port, "wav", bytes(data))) == 1000


@pytest.mark.parametrize("name", FORMATS)
@pytest.mark.parametrize(
    "data",
    [
        b"\0",
        os.urandom(100_000),
        bytes(100_000),
        b"ffconcat version 1.0\nfile a.wav\n",
        b"#EXTM3U\n#EXTINF:1,\nhttp://127.0.0.1/a.wav\n",
    ],
    ids=["one-byte", "random", "zeros", "concat", "playlist"],
)
def test_other_content_is_refused(port: int, name: str, data: bytes) -> None:
    assert refused(clean(port, name, data)) == (415, "unsupported_audio")


def test_empty_body_is_refused(port: int) -> None:
    assert refused(clean(port, "wav", b"")) == (415, "unsupported_audio")


@pytest.mark.parametrize("actual", FORMATS)
def test_content_must_match_the_declared_format(port: int, actual: str) -> None:
    data = samples.make(actual, 1.0)
    for declared in FORMATS:
        if declared != actual:
            expected = (415, "unsupported_audio")
            assert refused(clean(port, declared, data)) == expected, declared


def test_file_with_no_sound_is_refused(port: int) -> None:
    import av  # type: ignore[import-not-found,unused-ignore]

    target = io.BytesIO()
    with av.open(target, "w", format="webm") as output:
        stream = output.add_stream("libvpx", rate=10)
        stream.codec_context.width = stream.codec_context.height = 64
        stream.codec_context.pix_fmt = "yuv420p"
        for _ in range(3):
            output.mux(stream.encode(av.VideoFrame(64, 64, "yuv420p")))
        output.mux(stream.encode(None))
    assert refused(clean(port, "webm", target.getvalue())) == (415, "unsupported_audio")
    headers_only = samples.make("wav", 1.0)
    headers_only = headers_only[: headers_only.index(b"data")] + b"data\0\0\0\0"
    assert refused(clean(port, "wav", headers_only)) == (415, "unsupported_audio")


@pytest.mark.parametrize("name", ["wav", "flac", "m4a"])
def test_detectable_truncation_is_refused(port: int, name: str) -> None:
    # With the index in front, as phones and editors write it, a cut file still opens.
    options = {"moov_size": "20000"} if name == "m4a" else None
    data = samples.make(name, 4.0, options=options)
    assert milliseconds(clean(port, name, data)) >= 3990
    for part in (0.5, 0.8):
        cut = data[: int(len(data) * part)]
        assert refused(clean(port, name, cut)) == (415, "unsupported_audio")


@pytest.mark.parametrize("name", ["mp3", "ogg", "webm"])
def test_undetectable_truncation_reports_only_what_is_there(port: int, name: str) -> None:
    data = samples.make(name, 4.0)
    reply = clean(port, name, data[: len(data) // 2])
    if reply.status == 200:
        assert milliseconds(reply) < 2600
    else:
        assert refused(reply) == (415, "unsupported_audio")


def test_absurd_sample_rate_cannot_expand_in_one_step(port: int) -> None:
    data = bytearray(samples.make("wav", 1.0))
    data[24:32] = struct.pack("<II", 1, 4)
    assert refused(clean(port, "wav", bytes(data))) == (415, "unsupported_audio")


def test_small_file_that_grows_is_stopped() -> None:
    data = samples.make("flac", 600, silent=True, rate=8000)
    assert len(data) < 200_000
    with running({"MEDIA_BRIDGE_AUDIO_MAX_SECONDS": "60"}) as port:
        assert refused(clean(port, "flac", data)) == (413, "audio_too_large")
        assert milliseconds(clean(port, "flac", samples.make("flac", 59.0))) == 59000
    loud = samples.make("mp3", 5.0)
    with running({"MEDIA_BRIDGE_AUDIO_MAX_OUTPUT_BYTES": "20000"}) as port:
        assert refused(clean(port, "mp3", loud)) == (413, "audio_too_large")


def test_server_survives_a_timeout() -> None:
    with running() as port:
        data = samples.make("wav", 1.0)
        reply = send(port, data, headers={"X-Timeout-Seconds": "0.01"})
        assert refused(reply) == (413, "audio_too_large")
        assert milliseconds(clean(port, "wav", data)) == 1000
