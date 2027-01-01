"""The stored event of a streamed answer says how the stream ended, not how it began."""

from __future__ import annotations

import asyncio
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
import uvicorn

from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.contracts import DownstreamError, GatewayResponse, SealedGatewayRequest
from media_bridge_gateway.events import GatewayEvent
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.gateway.helpers import TEST_RAW_CREDENTIAL, RecordingDownstream, build_test_runtime

ROUTES = ["/v1/responses", "/v1/chat/completions"]


class RecordingEventSink:
    def __init__(self) -> None:
        self.events: list[GatewayEvent] = []

    def emit(self, event: GatewayEvent) -> None:
        self.events.append(event)


@asynccontextmanager
async def served(
    tmp_path: Path,
) -> AsyncIterator[tuple[httpx.AsyncClient, RecordingDownstream, RecordingEventSink]]:
    """Serve over TCP: the real server sends a streamed body from a task of its own."""

    runtime, downstream, assets = build_test_runtime(tmp_path)
    sink = RecordingEventSink()
    app = build_gateway_app(
        runtime=runtime,
        asset_store=assets,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=50, refill_per_second=50, max_keys=100, idle_ttl_seconds=60
        ),
        event_sink=sink,
    )
    listener = socket.create_server(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False, lifespan="on"))
    serving = asyncio.create_task(server.serve(sockets=[listener]))
    try:
        async with asyncio.timeout(5):
            while not server.started:
                await asyncio.sleep(0.01)
        async with httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{listener.getsockname()[1]}",
            headers={"Authorization": f"Bearer {TEST_RAW_CREDENTIAL}"},
        ) as client:
            yield client, downstream, sink
    finally:
        downstream.stream_release.set()
        server.should_exit = True
        await asyncio.wait_for(serving, timeout=10)


def question(route: str) -> dict[str, object]:
    body: dict[str, object] = (
        {"input": "hello"}
        if route == "/v1/responses"
        else {"messages": [{"role": "user", "content": "hello"}]}
    )
    return {"model": "text-model", "stream": True, **body}


async def only_event(sink: RecordingEventSink) -> GatewayEvent:
    async with asyncio.timeout(5):
        while not sink.events:
            await asyncio.sleep(0.01)
    assert len(sink.events) == 1
    return sink.events[0]


@pytest.mark.asyncio
@pytest.mark.parametrize("route", ROUTES)
async def test_stream_that_fails_partway_is_stored_with_its_error(
    tmp_path: Path, route: str
) -> None:
    async with served(tmp_path) as (client, downstream, sink):
        downstream.stream_error = DownstreamError("downstream_transport", "Failed safely.")
        downstream.stream_release.set()
        response = await client.post(route, json=question(route))
        event = await only_event(sink)
    assert response.status_code == 200
    assert "downstream_transport" in response.text
    assert (event.status_code, event.model_id) == ("downstream_transport", "text-model")


@pytest.mark.asyncio
@pytest.mark.parametrize("route", ROUTES)
async def test_stream_the_caller_leaves_is_not_stored_as_completed(
    tmp_path: Path, route: str
) -> None:
    async with served(tmp_path) as (client, downstream, sink):
        async with client.stream("POST", route, json=question(route)) as response:
            assert response.status_code == 200
            await asyncio.wait_for(downstream.stream_started.wait(), timeout=5)
        event = await only_event(sink)
    assert (event.status_code, event.model_id) == ("stream_interrupted", "text-model")


@pytest.mark.asyncio
@pytest.mark.parametrize("route", ROUTES)
async def test_stream_that_breaks_unexpectedly_is_not_stored_as_completed(
    tmp_path: Path, route: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with served(tmp_path) as (client, downstream, sink):
        monkeypatch.setattr(downstream, "stream_error", RuntimeError("unexpected"))
        downstream.stream_release.set()
        with pytest.raises(httpx.RemoteProtocolError):
            await client.post(route, json=question(route))
        event = await only_event(sink)
    assert event.status_code == "stream_interrupted"


@pytest.mark.asyncio
@pytest.mark.parametrize("leaves_at_once", [False, True])
@pytest.mark.parametrize("route", ROUTES)
async def test_stream_that_finishes_is_still_stored_as_completed(
    tmp_path: Path, route: str, monkeypatch: pytest.MonkeyPatch, leaves_at_once: bool
) -> None:
    """Also when the caller hangs up on the last event, before the source has wound down."""

    async with served(tmp_path) as (client, downstream, sink):
        real = downstream.invoke

        async def finished(request: SealedGatewayRequest) -> GatewayResponse:
            result = await real(request)

            async def body() -> AsyncIterator[bytes]:
                yield (
                    b'event: response.completed\ndata: {"type":"response.completed",'
                    b'"response":{"id":"resp_gateway","status":"completed","output":[]}}\n\n'
                )
                # Chat sends its last event only after the source ends.
                if leaves_at_once and route == "/v1/responses":
                    await downstream.stream_release.wait()

            return replace(result, stream=body())

        monkeypatch.setattr(downstream, "invoke", finished)
        last = "response.completed" if route == "/v1/responses" else "[DONE]"
        async with client.stream("POST", route, json=question(route)) as response:
            async for line in response.aiter_lines():
                if leaves_at_once and last in line and line.startswith("data:"):
                    break
        event = await only_event(sink)
    assert response.status_code == 200
    assert event.status_code == "completed"
