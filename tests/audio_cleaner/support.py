from __future__ import annotations

import http.client
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import NamedTuple

from deploy.images.audio import server


class Reply(NamedTuple):
    status: int
    headers: dict[str, str]
    body: bytes


@contextmanager
def running(
    environment: dict[str, str] | None = None, command: tuple[str, ...] | None = None
) -> Iterator[int]:
    settings = server.Settings.from_environment(environment or {})
    arguments = {} if command is None else {"command": command}
    cleaner = server.CleanerServer(("127.0.0.1", 0), settings, **arguments)
    thread = threading.Thread(target=cleaner.serve_forever, daemon=True)
    thread.start()
    try:
        yield cleaner.server_address[1]
    finally:
        cleaner.shutdown()
        cleaner.server_close()
        thread.join(timeout=5)


def send(
    port: int,
    body: bytes = b"audio",
    *,
    path: str = "/clean?format=wav",
    method: str = "POST",
    headers: dict[str, str] | None = None,
) -> Reply:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=40)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return Reply(response.status, dict(response.getheaders()), response.read())
    finally:
        connection.close()
