"""One request waiting for the database must not hold up every other request."""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy.exc import OperationalError

from media_bridge import backends
from media_bridge.backends import (
    BackendStatus,
    OcrResult,
    OpenAICompatibleVisionBackend,
    SolarAnalysisBackend,
    UpstageOcrBackend,
    VisionResult,
)
from media_bridge.llm_backends import ProviderChatError, build_llm_backend
from media_bridge.openai_chat import TextGenerationOptions
from media_bridge_control.audit import OperationalEventWriter
from media_bridge_gateway import events
from media_bridge_gateway.contracts import GatewayResponse
from media_bridge_gateway.entrypoints import build_gateway_process_from_environment
from media_bridge_gateway.provider_accounting import (
    ProviderRequestContext,
    RecordedOcrBackend,
    RecordedVisionBackend,
    current_provider_request,
)
from tests.gateway.helpers import TEST_RAW_CREDENTIAL
from tests.gateway.integration.test_direct_media_policy import GLOBAL, gateway
from tests.gateway.unit.test_entrypoint import _install_valid_gateway_environment
from tests.unit.test_vision_metadata import scene


def png_bytes() -> bytes:
    output = BytesIO()
    scene((16, 16)).save(output, "PNG")
    return output.getvalue()


def values(name: str) -> dict[str, Any]:
    return {
        "request_id": name, "event_type": "gateway.status", "model_id": None,
        "policy_version": 1, "status_code": "completed", "latency_bucket": "lt_1s",
        "size_bucket": None, "created_at": datetime(2027, 1, 2, tzinfo=UTC),
    }


class StalledWriter:
    """A database that answers only once it is released."""

    def __init__(self) -> None:
        self.released = threading.Event()
        self.started = threading.Event()
        self.written: list[dict[str, Any]] = []

    def write(self, **event: Any) -> None:
        self.started.set()
        self.released.wait(timeout=20)
        if event["request_id"] == "broken":
            raise RuntimeError("database refused do-not-log-this")
        self.written.append(event)


def test_event_is_handed_over_without_waiting_and_kept_in_order() -> None:
    stalled = StalledWriter()
    writer = events.BackgroundEventWriter(stalled)
    started = time.monotonic()
    for name in ("first", "broken", "last"):
        writer.write(**values(name))
    assert time.monotonic() - started < 1
    assert stalled.written == []
    stalled.released.set()
    writer.close(timeout=5)
    assert stalled.written == [values("first"), values("last")]


def test_failed_and_dropped_events_are_named_in_the_log(caplog: pytest.LogCaptureFixture) -> None:
    stalled = StalledWriter()
    writer = events.BackgroundEventWriter(stalled, max_pending=1)
    writer.write(**values("broken"))
    assert stalled.started.wait(timeout=5)
    writer.write(**values("waiting"))
    writer.write(**values("dropped"))
    stalled.released.set()
    writer.close(timeout=5)
    assert [event["request_id"] for event in stalled.written] == ["waiting"]
    messages = [record.getMessage() for record in caplog.records]
    assert "gateway_operational_event_write_failed request_id='broken' error=RuntimeError" in (
        messages
    )
    assert "gateway_operational_event_dropped request_id='dropped'" in messages
    assert "do-not-log-this" not in caplog.text


def test_closing_does_not_wait_forever_for_a_stalled_database(
    caplog: pytest.LogCaptureFixture,
) -> None:
    stalled = StalledWriter()
    writer = events.BackgroundEventWriter(stalled, max_pending=1)
    writer.write(**values("first"))
    assert stalled.started.wait(timeout=5)
    writer.write(**values("second"))
    started = time.monotonic()
    writer.close(timeout=0.2)
    assert time.monotonic() - started < 2
    assert "gateway_operational_events_unwritten" in caplog.text
    stalled.released.set()


@pytest.mark.asyncio
async def test_gateway_answers_while_the_event_write_is_stalled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    stalled = StalledWriter()
    monkeypatch.setattr(OperationalEventWriter, "write", lambda _self, **e: stalled.write(**e))
    process = build_gateway_process_from_environment()
    timer = threading.Timer(3, stalled.released.set)
    timer.start()
    transport = httpx.ASGITransport(app=process.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
        started = time.monotonic()
        for _ in range(3):
            response = await client.get("/v1/models")
            assert response.status_code == 401
        elapsed = time.monotonic() - started
    assert stalled.started.wait(timeout=5), "no event reached the writer"
    stalled.released.set()
    timer.cancel()
    await process.close()
    assert elapsed < 2
    assert len(stalled.written) == 3


def _client() -> httpx.AsyncClient:
    async def answer(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


Call = Callable[[Callable[[], str]], Awaitable[Any]]


async def _ocr(loader: Callable[[], str]) -> Any:
    backend = UpstageOcrBackend(
        endpoint="https://api.upstage.test/v1", api_key_env=None, credential_loader=loader,
        client=_client(),
    )
    return await backend.extract(data=png_bytes(), mime_type="image/png", filename=None)


async def _vision(loader: Callable[[], str]) -> Any:
    backend = OpenAICompatibleVisionBackend(
        endpoint="https://vision.test/v1", model="m", api_key_env=None, credential_loader=loader,
        client=_client(),
    )
    return await backend.describe(data=png_bytes(), mime_type="image/png", profile="generic")


async def _solar(loader: Callable[[], str]) -> Any:
    backend = SolarAnalysisBackend(
        endpoint="https://api.upstage.test/v1/chat/completions", model="solar-pro4",
        api_key_env=None, credential_loader=loader, client=_client(),
    )
    return await backend.analyze(context="c", user_request="q")


def _llm(loader: Callable[[], str]) -> Any:
    return build_llm_backend(
        {
            "catalog_id": "upstage-solar", "protocol": "openai-chat-completions",
            "endpoint": "https://api.upstage.ai/v1/chat/completions", "model_id": "solar-pro4",
            "reasoning_effort": "provider_default",
        },
        credential_loader=loader, client=_client(),
    )


async def _analyze(loader: Callable[[], str]) -> Any:
    return await _llm(loader).analyze(context="c", user_request="q")


async def _chat(loader: Callable[[], str]) -> Any:
    try:
        return await _llm(loader).generate_chat(
            input_value="q", options=TextGenerationOptions(), stream=False
        )
    except ProviderChatError as error:
        return error


CALLS = [_ocr, _vision, _solar, _analyze, _chat]


@pytest.mark.asyncio
@pytest.mark.parametrize("call", CALLS)
async def test_reading_the_provider_key_leaves_other_requests_running(call: Call) -> None:
    loading, other_ran = threading.Event(), threading.Event()
    ran_during_load: list[bool] = []

    def loader() -> str:
        loading.set()
        ran_during_load.append(other_ran.wait(timeout=2))
        return "synthetic"

    async def other_request() -> None:
        while not loading.is_set():
            await asyncio.sleep(0.01)
        other_ran.set()

    await asyncio.gather(call(loader), other_request())
    assert ran_during_load == [True]


@pytest.mark.asyncio
@pytest.mark.parametrize("call", CALLS)
async def test_a_key_that_never_arrives_is_a_named_failure(
    call: Call, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backends, "CREDENTIAL_WAIT_SECONDS", 0.2)
    released = threading.Event()

    def loader() -> str:
        released.wait(timeout=3)
        return "synthetic"

    started = time.monotonic()
    result = await call(loader)
    elapsed = time.monotonic() - started
    released.set()
    assert elapsed < 2
    assert getattr(result, "code", None) == "configuration" or (
        result.status is BackendStatus.FAILURE and result.error_code == "configuration"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("call", CALLS)
async def test_a_database_error_while_reading_the_key_is_a_named_failure(
    call: Call, caplog: pytest.LogCaptureFixture
) -> None:
    def loader() -> str:
        raise OperationalError("select do-not-log-this", {}, Exception("connection lost"))

    result = await call(loader)
    assert getattr(result, "code", None) == "configuration" or (
        result.status is BackendStatus.FAILURE and result.error_code == "configuration"
    )
    assert "provider_credential_unavailable error=OperationalError" in [
        record.getMessage() for record in caplog.records
    ]
    assert "do-not-log-this" not in caplog.text


@pytest.mark.parametrize("broken", ["downstream", "http_client"])
def test_waiting_events_are_written_even_if_another_part_fails_to_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: str
) -> None:
    """A provider connection left from the server's own loop makes closing the client fail."""

    _install_valid_gateway_environment(tmp_path, monkeypatch)
    stalled = StalledWriter()
    monkeypatch.setattr(OperationalEventWriter, "write", lambda _self, **e: stalled.write(**e))
    process = build_gateway_process_from_environment()
    closed: list[str] = []
    monkeypatch.setattr(process.database, "close", lambda: closed.append("database"))

    async def refuse() -> None:
        raise RuntimeError("Event loop is closed")

    monkeypatch.setattr(
        getattr(process, broken), "close" if broken == "downstream" else "aclose", refuse
    )
    process.event_writer.write(**values("waiting"))
    stalled.released.set()
    with pytest.raises(RuntimeError, match="Event loop is closed"):
        asyncio.run(process.close())
    assert stalled.written == [values("waiting")]
    assert closed == ["database"]


class RefusingWriter:
    def start(self, *_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("database refused do-not-log-this")


class NeverCalled:
    async def extract(self, **_kwargs: Any) -> OcrResult:
        raise AssertionError("sent without an accounting record")

    async def describe(self, **_kwargs: Any) -> VisionResult:
        raise AssertionError("sent without an accounting record")


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["OCR", "VISION"])
async def test_accounting_failure_leaves_its_kind_in_the_log(
    stage: str, caplog: pytest.LogCaptureFixture
) -> None:
    token = current_provider_request.set(
        ProviderRequestContext("client-a", "request-1", "a" * 64, "b" * 64, 1)
    )
    writer: Any = RefusingWriter()
    backend: Any = NeverCalled()
    try:
        result: Any = (
            await RecordedOcrBackend(backend, writer, "p").extract(
                data=b"x", mime_type="image/png", filename=None
            )
            if stage == "OCR"
            else await RecordedVisionBackend(backend, writer, "p", "m").describe(
                data=b"x", mime_type="image/png", profile="generic"
            )
        )
    finally:
        current_provider_request.reset(token)
    assert result.error_code == "accounting_unavailable"
    assert (
        f"provider_accounting_failed request_id='request-1' stage={stage} step=start"
        " error=RuntimeError"
    ) in [record.getMessage() for record in caplog.records]
    assert "do-not-log-this" not in caplog.text


def test_chat_answer_that_cannot_be_converted_is_not_stored_as_completed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    emitted: list[Any] = []
    monkeypatch.setattr(
        "media_bridge_gateway.events.NullGatewayEventSink.emit",
        lambda _self, event: emitted.append(event),
    )
    with gateway(tmp_path, GLOBAL) as (client, _calls, downstream):

        async def malformed(_request: object) -> GatewayResponse:
            return GatewayResponse(
                body=json.dumps({"unexpected": True}).encode(), content_type="application/json",
                response_id="resp_1", status_code=200,
            )

        monkeypatch.setattr(downstream, "invoke", malformed)
        response = client.post(
            "/v1/chat/completions",
            headers={"Authorization": f"Bearer {TEST_RAW_CREDENTIAL}"},
            json={"model": "text-model", "messages": [{"role": "user", "content": "hi"}]},
        )
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "invalid_downstream_response"
    assert [event.status_code for event in emitted] == ["invalid_downstream_response"]
