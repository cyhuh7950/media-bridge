"""The HTTP side. The child is replaced, so these tests do not need PyAV."""

from __future__ import annotations

import json
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

from deploy.images.audio import server
from tests.audio_cleaner.support import Reply, running, send


def child(code: str) -> tuple[str, ...]:
    return (sys.executable, "-c", "import sys,time\ndata=sys.stdin.buffer.read()\n" + code)


ECHO = child("sys.stdout.buffer.write(b'1500\\nfLaC'+data)")
SLOW = child("time.sleep(1.5)\nsys.stdout.buffer.write(b'1\\nfLaC')")
STUCK = child("time.sleep(60)")


def error(reply: Reply) -> tuple[int, str]:
    assert reply.headers["Content-Type"] == "application/json"
    return reply.status, json.loads(reply.body)["error"]


def test_input_limit_is_the_one_of_the_gateway() -> None:
    contracts = pytest.importorskip("media_bridge.contracts")
    settings = server.Settings.from_environment({})
    assert settings.max_input_bytes == contracts.MAX_MEDIA_BYTES


def test_defaults() -> None:
    settings = server.Settings.from_environment({})
    assert settings == server.Settings(
        max_input_bytes=32 * 1024 * 1024,
        max_output_bytes=32 * 1024 * 1024,
        max_seconds=14400,
        wall_seconds=20,
        parallel=2,
        port=8090,
    )


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MAX_INPUT_BYTES", str(32 * 1024 * 1024 + 1)),
        ("MAX_OUTPUT_BYTES", "0"),
        ("MAX_SECONDS", "-1"),
        ("WALL_SECONDS", "ten"),
        ("PARALLEL", "0"),
        ("PORT", "70000"),
    ],
)
def test_settings_out_of_range_stop_the_start(name: str, value: str) -> None:
    with pytest.raises(ValueError, match=f"MEDIA_BRIDGE_AUDIO_{name}"):
        server.Settings.from_environment({f"MEDIA_BRIDGE_AUDIO_{name}": value})


def test_returns_the_cleaned_sound_and_its_length() -> None:
    with running(command=ECHO) as port:
        reply = send(port, b"body")
    assert reply.status == 200
    assert reply.headers["Content-Type"] == "audio/flac"
    assert reply.headers["X-Audio-Milliseconds"] == "1500"
    assert reply.headers["Content-Length"] == "8"
    assert reply.body == b"fLaCbody"


def test_health_answers_while_cleaning_is_busy() -> None:
    with running({"MEDIA_BRIDGE_AUDIO_PARALLEL": "1"}, SLOW) as port:
        worker = threading.Thread(target=send, args=(port,))
        worker.start()
        time.sleep(0.3)
        started = time.monotonic()
        assert send(port, b"", path="/health", method="GET").status == 200
        assert time.monotonic() - started < 1
        worker.join()


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (server.EXIT_UNSUPPORTED, (415, "unsupported_audio")),
        (server.EXIT_TOO_LARGE, (413, "audio_too_large")),
        (1, (500, "cleaning_failed")),
    ],
)
def test_child_result_becomes_an_error_code(code: int, expected: tuple[int, str]) -> None:
    with running(command=child(f"sys.exit({code})")) as port:
        assert error(send(port)) == expected


@pytest.mark.parametrize("output", ["", "fLaC", "-5\\nfLaC", "0\\nfLaC", "12\\nRIFF"])
def test_broken_child_output_is_not_passed_on(output: str) -> None:
    with running(command=child(f"sys.stdout.buffer.write(b'{output}')")) as port:
        assert error(send(port)) == (500, "cleaning_failed")


def test_output_over_the_limit_is_refused_even_if_the_child_ignores_it() -> None:
    flood = child("sys.stdout.buffer.write(b'1\\nfLaC'+b'x'*5_000_000)\ntime.sleep(60)")
    with running({"MEDIA_BRIDGE_AUDIO_MAX_OUTPUT_BYTES": "1024"}, flood) as port:
        started = time.monotonic()
        assert error(send(port)) == (413, "audio_too_large")
    assert time.monotonic() - started < 10


def test_child_is_killed_at_the_wall_limit() -> None:
    with running({"MEDIA_BRIDGE_AUDIO_WALL_SECONDS": "1"}, STUCK) as port:
        started = time.monotonic()
        assert error(send(port)) == (413, "audio_too_large")
    assert 0.9 < time.monotonic() - started < 5


def test_caller_may_shorten_the_limit_but_not_extend_it() -> None:
    with running(command=STUCK) as port:
        started = time.monotonic()
        reply = send(port, headers={"X-Timeout-Seconds": "0.5"})
        assert error(reply) == (413, "audio_too_large")
        assert time.monotonic() - started < 5
    with running({"MEDIA_BRIDGE_AUDIO_WALL_SECONDS": "1"}, STUCK) as port:
        started = time.monotonic()
        assert send(port, headers={"X-Timeout-Seconds": "60"}).status == 413
        assert time.monotonic() - started < 5


def test_busy_after_a_short_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "QUEUE_SECONDS", 0.2)
    with running({"MEDIA_BRIDGE_AUDIO_PARALLEL": "1"}, SLOW) as port:
        first: list[Reply] = []
        worker = threading.Thread(target=lambda: first.append(send(port)))
        worker.start()
        time.sleep(0.5)
        assert error(send(port)) == (503, "busy")
        worker.join()
        assert first[0].status == 200
        assert send(port).status == 200


def test_bodies_in_memory_are_bounded() -> None:
    with running({"MEDIA_BRIDGE_AUDIO_PARALLEL": "1"}, ECHO) as port:
        stalled = []
        for _ in range(1 + server.WAITING_BODIES):
            client = socket.create_connection(("127.0.0.1", port))
            client.sendall(b"POST /clean?format=wav HTTP/1.1\r\nContent-Length: 9\r\n\r\nx")
            stalled.append(client)
        time.sleep(0.5)
        # Large enough that the answer comes before the whole body is sent.
        assert error(send(port, b"x" * 8_000_000)) == (503, "busy")
        for client in stalled:
            client.close()
        time.sleep(0.5)
        assert send(port).status == 200


def test_stalled_client_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "IDLE_SECONDS", 0.5)
    with (
        running(command=ECHO) as port,
        socket.create_connection(("127.0.0.1", port), timeout=5) as client,
    ):
        client.sendall(b"POST /clean?format=wav HTTP/1.1\r\nContent-Length: 9\r\n\r\nx")
        assert b"invalid_request" in client.makefile("rb").read()


def test_slow_sender_is_dropped_at_the_connection_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "CONNECTION_GRACE_SECONDS", 0)
    with (
        running({"MEDIA_BRIDGE_AUDIO_WALL_SECONDS": "1"}, ECHO) as port,
        socket.create_connection(("127.0.0.1", port), timeout=5) as client,
    ):
        started = time.monotonic()
        with pytest.raises(OSError):
            while time.monotonic() - started < 5:
                client.sendall(b"G")
                time.sleep(0.1)
        assert time.monotonic() - started < 4


def test_input_over_the_limit_is_refused() -> None:
    with running({"MEDIA_BRIDGE_AUDIO_MAX_INPUT_BYTES": "1024"}, ECHO) as port:
        assert send(port, b"x" * 1024).status == 200
        assert error(send(port, b"x" * 1025)) == (413, "audio_too_large")
        assert error(send(port, b"x" * 4_000_000)) == (413, "audio_too_large")


@pytest.mark.parametrize("name", ["aiff", "WAV", "concat", "hls", "../wav"])
def test_unknown_format_is_unsupported(name: str) -> None:
    with running(command=ECHO) as port:
        assert error(send(port, path=f"/clean?format={name}")) == (415, "unsupported_audio")


@pytest.mark.parametrize(
    ("method", "path", "headers"),
    [
        ("POST", "/clean", {}),
        ("POST", "/clean?format=wav&format=mp3", {}),
        ("POST", "/other?format=wav", {}),
        ("GET", "/clean?format=wav", {}),
        ("PUT", "/clean?format=wav", {}),
        ("POST", "/clean?format=wav", {"Content-Length": "abc"}),
        ("POST", "/clean?format=wav", {"Content-Length": "-1"}),
        ("POST", "/clean?format=wav", {"Transfer-Encoding": "chunked"}),
        ("POST", "/clean?format=wav", {"X-Timeout-Seconds": "nan"}),
        ("POST", "/clean?format=wav", {"X-Timeout-Seconds": "0"}),
        ("POST", "/clean?format=wav", {"X-Timeout-Seconds": "soon"}),
    ],
)
def test_invalid_requests(method: str, path: str, headers: dict[str, str]) -> None:
    with running(command=ECHO) as port:
        reply = send(port, b"", method=method, path=path, headers=headers)
    assert error(reply) == (400, "invalid_request")


def test_nothing_about_the_request_is_logged(capfd: pytest.CaptureFixture[str]) -> None:
    noisy = child("sys.stderr.write('PRIVATE')\nsys.exit(1)")
    with running(command=noisy) as port:
        send(port, b"PRIVATE", path="/clean?format=wav&name=PRIVATE")
        send(port, b"PRIVATE", path="/clean?format=PRIVATE")
    captured = capfd.readouterr()
    assert "PRIVATE" not in captured.out + captured.err


def test_server_uses_only_the_standard_library() -> None:
    source = Path(server.__file__).read_text(encoding="utf-8")
    names = {
        line.split()[1].split(".")[0]
        for line in source.splitlines()
        if line.startswith(("import ", "from "))
    }
    assert names <= set(sys.stdlib_module_names) | {"__future__"}
