"""A caller that leaves mid-conversion: sent calls settle, files go, the rest is not sent."""

from __future__ import annotations

import asyncio
import json
import socket
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn

from media_bridge.backends import AnthropicVisionBackend, UpstageOcrBackend
from media_bridge_control.db import Database
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.provider_accounting import (
    AttemptReservation,
    ProviderAttemptWriter,
    RecordedOcrBackend,
    RecordedVisionBackend,
)
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.control.integration.test_direct_media_accounting import (
    VISION_MICROS,
    add_vision_price,
    allocation_states,
    budget_of,
    database,  # noqa: F401
)
from tests.control.integration.test_unlimited_budget import PAGE_MICROS, add_page_price
from tests.gateway.helpers import TEST_RAW_CREDENTIAL, build_test_runtime, image_uri
from tests.gateway.integration.test_direct_media_policy import GLOBAL, declared
from tests.gateway.integration.test_history_images import conversation

IMAGES = 9
ROUTES = ["/v1/chat/completions", "/v1/responses", "/v1/prepare", "/mcp"]


class Providers:
    """OCR and description services whose answers wait until the test lets them go."""

    def __init__(self, *, hold: str = "ocr.test", time_out_at: int | None = None) -> None:
        self.calls: list[str] = []
        self.answered = 0
        self.release = threading.Event()
        self._hold = hold
        self._time_out_at = time_out_at

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        self.calls.append(host)
        number = len(self.calls)
        if number == self._time_out_at:
            await asyncio.sleep(0.05)
            raise httpx.ReadTimeout("synthetic", request=request)
        while host == self._hold and not self.release.is_set():
            await asyncio.sleep(0.01)
        self.answered += 1
        if host == "vision.test":
            return httpx.Response(
                200,
                json={
                    "content": [{"type": "text", "text": "A blue sky"}],
                    "usage": {"input_tokens": 42, "output_tokens": 9},
                },
            )
        return httpx.Response(200, json={"text": "ERROR 104", "usage": {"pages": 1}})


class WatchedWriter(ProviderAttemptWriter):
    """Keeps how each reservation ended: the product turns its errors into a plain failure."""

    def __init__(self, database: Database) -> None:  # noqa: F811
        super().__init__(database)
        self.reservations: list[list[str]] = []

    def start(self, *args: Any, **kwargs: Any) -> AttemptReservation:
        ending = ["waiting"]
        self.reservations.append(ending)
        try:
            reserved = super().start(*args, **kwargs)
        except Exception as error:
            ending[0] = repr(error)
            raise
        ending[0] = "reserved"
        return reserved


class Gateway:
    def __init__(
        self, port: int, downstream: Any, media: Path, writer: WatchedWriter
    ) -> None:
        self.port, self.downstream, self._media = port, downstream, media
        self.writer = writer

    def files(self) -> list[Path]:
        return list(self._media.glob("media-bridge-*"))


@contextmanager
def live_gateway(
    database: Database,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    providers: Providers,
    **options: Any,
) -> Iterator[Gateway]:
    """A real server on a real socket: test clients never drop a connection."""
    media = tmp_path / "media"
    media.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(media))
    http = httpx.AsyncClient(transport=httpx.MockTransport(providers))
    writer = WatchedWriter(database)
    common: dict[str, Any] = {
        "api_key_env": None, "credential_loader": lambda: "synthetic", "client": http,
    }
    ocr = UpstageOcrBackend(endpoint="https://ocr.test/v1", **common)
    vision = AnthropicVisionBackend(
        endpoint="https://vision.test/v1", model="vision-model", **common
    )
    runtime, downstream, assets = build_test_runtime(
        tmp_path,
        ocr=RecordedOcrBackend(ocr, writer, "ocr"),
        vision=RecordedVisionBackend(vision, writer, "vision", "vision-model"),
        scopes=["mcp:invoke", "responses:invoke", "accounting:invoke"],
    )
    downstream.stream_release.set()
    app = build_gateway_app(
        runtime=runtime,
        asset_store=assets,
        v2_settings=GLOBAL,
        **options,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
        ),
    )
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        wait_for(lambda: server.started)
        yield Gateway(server.servers[0].sockets[0].getsockname()[1], downstream, media, writer)
    finally:
        providers.release.set()
        server.should_exit = True
        thread.join(20)
        asyncio.run(http.aclose())


def wait_for(
    condition: Callable[[], bool],
    seconds: float = 10,
    state: Callable[[], object] = lambda: "",
) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, f"condition was not met in time {state()}"
        time.sleep(0.01)


def stays(condition: Callable[[], bool], seconds: float = 0.5) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not condition():
            return False
        time.sleep(0.02)
    return True


def body_for(route: str) -> dict[str, Any]:
    if route in {"/v1/prepare", "/mcp"}:
        data = image_uri().partition(",")[2]
        image = {"type": "media", "media_type": "image",
                 "source": {"kind": "base64", "data": data}}
        request = {
            "target": {"registry_id": "text-model"},
            "content": [{"type": "text", "text": "Look"}, *[image] * IMAGES],
        }
        if route == "/v1/prepare":
            return request
        return {
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "prepare_for_model", "arguments": request},
        }
    return conversation(route, [("user", "One", 5), ("user", "Two", IMAGES - 5)])


def send_and_keep_open(
    port: int, route: str, payload: dict[str, Any] | None = None
) -> socket.socket:
    body = json.dumps(payload or body_for(route)).encode()
    headers = [
        ("Host", f"127.0.0.1:{port}"),
        ("Authorization", f"Bearer {TEST_RAW_CREDENTIAL}"),
        ("Content-Type", "application/json"),
        ("Accept", "application/json, text/event-stream"),
        ("Content-Length", str(len(body))),
        *declared("GLOBAL"),
    ]
    head = "".join(f"{name}: {value}\r\n" for name, value in headers)
    connection = socket.create_connection(("127.0.0.1", port), timeout=10)
    connection.sendall(f"POST {route} HTTP/1.1\r\n{head}\r\n".encode() + body)
    return connection


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("stage", ["ocr.test", "vision.test"])
def test_caller_leaving_stops_unsent_calls_and_settles_sent_ones(
    database: Database,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    route: str,
    stage: str,
) -> None:
    add_page_price(database, None)
    add_vision_price(database)
    providers = Providers(hold=stage)
    with live_gateway(database, tmp_path, monkeypatch, providers) as gateway:
        connection = send_and_keep_open(gateway.port, route)
        sent = 4 if stage == "ocr.test" else 8
        wait_for(
            lambda: len(providers.calls) == sent,
            state=lambda: (providers.calls, gateway.writer.reservations),
        )
        assert gateway.files()
        connection.close()
        time.sleep(0.3)
        providers.release.set()
        wait_for(lambda: providers.answered == sent)
        wait_for(lambda: not gateway.files())

        assert stays(lambda: len(providers.calls) == sent), len(providers.calls)
        assert gateway.files() == []
        assert gateway.downstream.requests == []
    assert allocation_states(database) == ["SETTLED"] * sent
    budget = budget_of(database)
    assert budget is not None
    spent = 4 * PAGE_MICROS + (4 * VISION_MICROS if sent == 8 else 0)
    assert (budget.spent_micros, budget.held_micros) == (spent, 0)


def test_provider_timeout_holds_its_cost_and_settles_the_others(
    database: Database,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    add_page_price(database, None)
    add_vision_price(database)
    providers = Providers(time_out_at=2)
    with live_gateway(database, tmp_path, monkeypatch, providers) as gateway:
        connection = send_and_keep_open(gateway.port, "/v1/chat/completions")
        wait_for(lambda: len(providers.calls) == 4)
        time.sleep(0.3)
        providers.release.set()
        answer = ""
        while "ocr_failed" not in answer and (piece := connection.recv(65536)):
            answer += piece.decode()
        connection.close()

        assert "ocr_failed" in answer
        assert len(providers.calls) == 4
        assert gateway.files() == []
        assert gateway.downstream.requests == []
    # Nobody can tell whether the timed-out call was billed, so its amount stays reserved.
    assert sorted(str(state) for state in allocation_states(database)) == [
        "HOLD", "SETTLED", "SETTLED", "SETTLED",
    ]
    budget = budget_of(database)
    assert budget is not None
    assert (budget.spent_micros, budget.held_micros) == (3 * PAGE_MICROS, PAGE_MICROS)
