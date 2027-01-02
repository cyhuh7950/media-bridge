"""HTTP front of the audio cleaner. Standard library only; PyAV runs in a child per request."""

from __future__ import annotations

import json
import math
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

# Shared with clean.py, which is a separate program and is not imported here.
EXIT_UNSUPPORTED = 3
EXIT_TOO_LARGE = 4

FORMATS = frozenset({"wav", "mp3", "m4a", "ogg", "webm", "flac"})
CHILD = (sys.executable, "-I", str(Path(__file__).with_name("clean.py")))
MIB = 1024 * 1024
# Requests that hold a body while they wait for a free child.
WAITING_BODIES = 2
QUEUE_SECONDS = 2.0
IDLE_SECONDS = 10.0
# How long a connection may live beyond the time limit for cleaning.
CONNECTION_GRACE_SECONDS = 15.0
REFUSAL_DRAIN_SECONDS = 2.0
MAX_CONNECTIONS = 32


@dataclass(frozen=True)
class Settings:
    max_input_bytes: int
    max_output_bytes: int
    max_seconds: int
    wall_seconds: int
    parallel: int
    port: int

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> Settings:
        def read(name: str, default: int, low: int, high: int) -> int:
            key = f"MEDIA_BRIDGE_AUDIO_{name}"
            try:
                value = int(environment.get(key) or default)
            except ValueError:
                value = low - 1
            if not low <= value <= high:
                raise ValueError(f"{key} must be a whole number from {low} to {high}")
            return value

        return cls(
            max_input_bytes=read("MAX_INPUT_BYTES", 32 * MIB, 1024, 32 * MIB),
            max_output_bytes=read("MAX_OUTPUT_BYTES", 32 * MIB, 1024, 64 * MIB),
            max_seconds=read("MAX_SECONDS", 14400, 1, 86400),
            wall_seconds=read("WALL_SECONDS", 20, 1, 120),
            parallel=read("PARALLEL", 2, 1, 4),
            port=read("PORT", 8090, 1024, 65535),
        )


class RefusedError(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


def invalid_request() -> RefusedError:
    return RefusedError(400, "invalid_request")


def too_large() -> RefusedError:
    return RefusedError(413, "audio_too_large")


class CleanerServer(ThreadingHTTPServer):
    def __init__(
        self,
        address: tuple[str, int],
        settings: Settings,
        command: tuple[str, ...] = CHILD,
    ) -> None:
        self.settings = settings
        self.command = command
        self.children = threading.BoundedSemaphore(settings.parallel)
        self.bodies = threading.BoundedSemaphore(settings.parallel + WAITING_BODIES)
        self.connections = threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(address, Handler)

    def process_request(self, request: Any, client_address: Any) -> None:
        if not self.connections.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        # The idle timeout alone would let a client send one byte at a time for ever.
        limit = threading.Timer(
            self.settings.wall_seconds + CONNECTION_GRACE_SECONDS, _disconnect, (request,)
        )
        limit.daemon = True
        limit.start()
        try:
            super().process_request_thread(request, client_address)
        finally:
            limit.cancel()
            self.connections.release()

    def handle_error(self, request: Any, client_address: Any) -> None:
        # The default prints a traceback and the address. A closed connection is not news.
        error = sys.exc_info()[1]
        if not isinstance(error, OSError):
            print(f"request failed: {type(error).__name__}", file=sys.stderr, flush=True)

    def clean(self, name: str, body: bytes, deadline: float) -> tuple[int, bytes]:
        wait = min(QUEUE_SECONDS, deadline - time.monotonic())
        if wait <= 0:
            raise too_large()
        if not self.children.acquire(timeout=wait):
            raise RefusedError(503, "busy")
        try:
            return self._run_child(name, body, deadline)
        finally:
            self.children.release()

    def _run_child(self, name: str, body: bytes, deadline: float) -> tuple[int, bytes]:
        settings = self.settings
        process = subprocess.Popen(  # noqa: S603 - fixed program; name is one of FORMATS
            [
                *self.command,
                name,
                str(settings.max_seconds),
                str(settings.max_output_bytes),
                str(settings.wall_seconds + 1),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            # Library messages may quote the file.
            stderr=subprocess.DEVNULL,
            # glibc reserves address space per thread otherwise, which the child limits.
            env={**os.environ, "MALLOC_ARENA_MAX": "1"},
        )
        assert process.stdin is not None
        assert process.stdout is not None
        alarm = threading.Timer(max(0.0, deadline - time.monotonic()), process.kill)
        alarm.daemon = True
        alarm.start()
        feeder = threading.Thread(target=_feed, args=(process.stdin, body), daemon=True)
        feeder.start()
        try:
            room = settings.max_output_bytes + 32
            output = process.stdout.read(room + 1)
            if len(output) > room:
                raise too_large()
            code = process.wait()
        finally:
            process.kill()
            process.wait()
            alarm.cancel()
            feeder.join()
            process.stdout.close()
        if code == EXIT_UNSUPPORTED:
            raise RefusedError(415, "unsupported_audio")
        if code == EXIT_TOO_LARGE or (code != 0 and time.monotonic() >= deadline):
            raise too_large()
        if code == 0:
            length, _, audio = output.partition(b"\n")
            if length.isdigit() and int(length) > 0 and audio.startswith(b"fLaC"):
                return int(length), audio
        print(f"cleaning failed: child ended with {code}", file=sys.stderr, flush=True)
        raise RefusedError(500, "cleaning_failed")


def _disconnect(connection: socket.socket) -> None:
    try:
        connection.shutdown(socket.SHUT_RDWR)
    except OSError:
        return


def _feed(pipe: Any, body: bytes) -> None:
    # The child may stop reading early; its exit code tells why.
    try:
        with pipe:
            pipe.write(body)
    except OSError:
        return


class Handler(BaseHTTPRequestHandler):
    server: CleanerServer
    server_version = "media-bridge-audio"
    sys_version = ""

    def setup(self) -> None:
        self.request.settimeout(IDLE_SECONDS)
        super().setup()

    def log_message(self, format: str, *args: Any) -> None:
        # Request lines are not logged.
        return

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        # Called by the base class for requests it cannot read and methods without a handler.
        self._refuse(invalid_request())

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/health":
            self._refuse(invalid_request())
            return
        self._send(200, "application/json", b'{"status": "ok"}')

    def do_POST(self) -> None:  # noqa: N802
        settings = self.server.settings
        started = time.monotonic()
        try:
            name = self._format()
            limit = self._time_limit(settings.wall_seconds)
            length = self._length()
            if length > settings.max_input_bytes:
                raise too_large()
            if not self.server.bodies.acquire(blocking=False):
                raise RefusedError(503, "busy")
            try:
                body = self._read(length)
                milliseconds, audio = self.server.clean(name, body, started + limit)
                self._send(200, "audio/flac", audio, {"X-Audio-Milliseconds": str(milliseconds)})
            finally:
                self.server.bodies.release()
        except RefusedError as error:
            self._refuse(error)

    def _format(self) -> str:
        target = urlsplit(self.path)
        names = parse_qs(target.query).get("format", [])
        if target.path != "/clean" or len(names) != 1:
            raise invalid_request()
        if names[0] not in FORMATS:
            raise RefusedError(415, "unsupported_audio")
        return names[0]

    def _time_limit(self, own: int) -> float:
        value = self.headers.get("X-Timeout-Seconds")
        if value is None:
            return own
        try:
            seconds = float(value)
        except ValueError:
            raise invalid_request() from None
        if not math.isfinite(seconds) or seconds <= 0:
            raise invalid_request()
        return min(seconds, own)

    def _length(self) -> int:
        values = self.headers.get_all("Content-Length") or []
        if "Transfer-Encoding" in self.headers or len(values) != 1:
            raise invalid_request()
        if not (values[0].isascii() and values[0].isdigit() and len(values[0]) < 20):
            raise invalid_request()
        return int(values[0])

    def _read(self, length: int) -> bytes:
        try:
            body = self.rfile.read(length)
        except TimeoutError:
            raise invalid_request() from None
        if len(body) != length:
            raise invalid_request()
        return body

    def _refuse(self, error: RefusedError) -> None:
        body = json.dumps({"error": error.code}).encode()
        self._send(error.status, "application/json", body)
        # Closing while the client still sends would reset the connection and lose the answer.
        self.connection.shutdown(socket.SHUT_WR)
        self.connection.settimeout(REFUSAL_DRAIN_SECONDS)
        end = time.monotonic() + REFUSAL_DRAIN_SECONDS
        while time.monotonic() < end and self.rfile.read1(65536):
            pass

    def _send(
        self, status: int, kind: str, body: bytes, headers: Mapping[str, str] | None = None
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)


def check_health(port: int) -> int:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
        return 0 if response.status == 200 else 1


def _stop(_signal: int, _frame: object) -> None:
    raise SystemExit(0)


def main(arguments: list[str]) -> int:
    settings = Settings.from_environment(os.environ)
    if arguments == ["--health"]:
        return check_health(settings.port)
    # As process 1 in a container, Python would ignore the stop signal.
    signal.signal(signal.SIGTERM, _stop)
    with CleanerServer(("0.0.0.0", settings.port), settings) as server:  # noqa: S104
        server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
