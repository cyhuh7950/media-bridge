"""Decode one untrusted audio file from stdin and write clean FLAC to stdout.

server.py runs this once per request: clean.py FORMAT MAX_SECONDS MAX_OUTPUT_BYTES CPU_SECONDS.
On success stdout holds the length in milliseconds, a newline and the FLAC file.
"""

from __future__ import annotations

import io
import sys

EXIT_UNSUPPORTED = 3
EXIT_TOO_LARGE = 4

RATE = 16000
MEMORY_BYTES = 512 * 1024 * 1024
# One packet of a file that claims a few samples per second would resample to hours of sound.
MIN_SOURCE_RATE = 4000
# A file this much shorter than its header says was cut off. Encoder padding stays below this.
MISSING_RATIO = 0.02
MISSING_SECONDS = 0.1

# The demuxer is always named. Guessing would also open playlists, which read other files.
DEMUXERS = {
    "wav": "wav",
    "mp3": "mp3",
    "m4a": "mp4",
    "ogg": "ogg",
    "webm": "matroska",
    "flac": "flac",
}
# Keeps the decoders for cover pictures and video away from untrusted data.
DECODERS = (
    "aac,alac,flac,mp3,mp3float,opus,libopus,vorbis,speex,libspeex,adpcm_ima_wav,adpcm_ms,"
    "pcm_alaw,pcm_mulaw,pcm_u8,pcm_s16le,pcm_s24le,pcm_s32le,pcm_f32le,pcm_f64le"
)


class UnsupportedAudioError(Exception):
    pass


class AudioTooLargeError(Exception):
    pass


def limit_process(cpu_seconds: int) -> None:
    if sys.platform == "win32":
        return
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    # No files: a core dump would put the recording on disk.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))


def wav_is_cut(data: bytes) -> bool:
    """FFmpeg silently corrects the length of a cut WAV, so look at the data chunk here."""
    offset = 12
    while offset + 8 <= len(data):
        size = int.from_bytes(data[offset + 4 : offset + 8], "little")
        if data[offset : offset + 4] == b"data":
            missing = offset + 8 + size - len(data)
            # Programs that write WAV to a pipe put a value near 2 or 4 GiB here.
            return size < 0x7FFF0000 and missing > size * MISSING_RATIO
        offset += 8 + size + size % 2
    return False


def clean(data: bytes, name: str, max_seconds: int, max_output_bytes: int) -> tuple[int, bytes]:
    # Only the image has PyAV. The limits must be in place before its libraries load.
    import av  # type: ignore[import-not-found,unused-ignore]

    if name == "wav" and wav_is_cut(data):
        raise UnsupportedAudioError
    allowed = DECODERS.split(",")
    target = io.BytesIO()
    samples = 0
    source_seconds = 0.0
    try:
        with (
            av.open(
                io.BytesIO(data),
                "r",
                format=DEMUXERS[name],
                container_options={
                    "codec_whitelist": DECODERS,
                    "protocol_whitelist": "none",
                },
            ) as source,
            av.open(target, "w", format="flac") as output,
        ):
            if not source.streams.audio:
                raise UnsupportedAudioError
            stream = source.streams.audio[0]
            if stream.codec_context is None or stream.codec_context.codec.name not in allowed:
                raise UnsupportedAudioError
            # One thread: each extra one reserves address space, and the request limit is per CPU.
            stream.codec_context.thread_count = 1
            encoder = output.add_stream("flac", rate=RATE)
            encoder.codec_context.layout = "mono"
            encoder.codec_context.format = "s16"
            resampler = av.AudioResampler("s16", "mono", RATE, threads=1)

            def write(frames: list[av.AudioFrame]) -> None:
                nonlocal samples
                for frame in frames:
                    # Source timestamps may jump or repeat; the sound itself is continuous.
                    frame.pts = samples
                    samples += frame.samples
                    output.mux(encoder.encode(frame))
                if samples > max_seconds * RATE or target.tell() > max_output_bytes:
                    raise AudioTooLargeError

            for decoded in source.decode(stream):
                if decoded.sample_rate < MIN_SOURCE_RATE:
                    raise UnsupportedAudioError
                source_seconds += decoded.samples / decoded.sample_rate
                if source_seconds > max_seconds:
                    raise AudioTooLargeError
                write(resampler.resample(decoded))
            write(resampler.resample(None))
            output.mux(encoder.encode(None))
            if name in {"flac", "m4a"} and stream.duration and stream.time_base:
                expected = float(stream.duration * stream.time_base)
                if source_seconds < expected * (1 - MISSING_RATIO) - MISSING_SECONDS:
                    raise UnsupportedAudioError
    except MemoryError as error:
        raise AudioTooLargeError from error
    except (av.FFmpegError, ValueError) as error:
        raise UnsupportedAudioError from error
    if not samples:
        raise UnsupportedAudioError
    result = target.getvalue()
    if len(result) > max_output_bytes:
        raise AudioTooLargeError
    return -(-samples * 1000 // RATE), result


def main(arguments: list[str]) -> int:
    name, max_seconds, max_output_bytes, cpu_seconds = arguments
    limit_process(int(cpu_seconds))
    try:
        milliseconds, result = clean(
            sys.stdin.buffer.read(), name, int(max_seconds), int(max_output_bytes)
        )
    except UnsupportedAudioError:
        return EXIT_UNSUPPORTED
    except (AudioTooLargeError, MemoryError):
        return EXIT_TOO_LARGE
    sys.stdout.buffer.write(b"%d\n" % milliseconds)
    sys.stdout.buffer.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
