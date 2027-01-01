"""A model that spends its whole output limit before answering is named, not called malformed."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from media_bridge.llm_backends import build_llm_backend
from media_bridge.receipts import GateReceiptSigner
from media_bridge_gateway import downstream as downstream_module
from media_bridge_gateway.downstream import ProviderResponsesDownstream
from tests.gateway.helpers import TEST_RAW_CREDENTIAL
from tests.gateway.integration.test_direct_media_policy import GLOBAL, gateway
from tests.gateway.integration.test_sampling_and_reasoning import SOLAR

PRIVATE = "do-not-log-this"
LIMIT = "downstream_output_limit"
LIMIT_MESSAGE = "Model used its whole output limit before answering."
MALFORMED = "downstream_invalid_response"
ROUTES = ["/v1/responses", "/v1/chat/completions"]
CALL = {
    "index": 0,
    "id": "call_1",
    "type": "function",
    "function": {"name": "find", "arguments": "{}"},
}


def answer(request: httpx.Request, message: dict[str, Any], reason: str) -> httpx.Response:
    message = {"reasoning": f"thinking {PRIVATE}", **message}
    if not json.loads(request.content).get("stream"):
        return httpx.Response(
            200, json={"choices": [{"message": message, "finish_reason": reason}]}
        )
    frames = [
        {"choices": [{"index": 0, "delta": message, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": reason}]},
    ]
    text = "".join(f"data: {json.dumps(frame)}\n\n" for frame in frames)
    return httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        content=(text + "data: [DONE]\n\n").encode(),
    )


def ask(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    message: dict[str, Any],
    reason: str,
    *,
    route: str,
    stream: bool,
) -> tuple[httpx.Response, list[str]]:
    """Return the gateway's answer and the failures it logged."""

    now = datetime(2026, 8, 24, tzinfo=UTC).timestamp()
    monkeypatch.setattr(downstream_module.time, "time", lambda: now)
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: answer(request, message, reason))
    )
    real = ProviderResponsesDownstream(
        snapshot={
            "registry": {"models": [{"id": "text-model", "provider_id": "p", "aliases": []}]},
            "providers": [{"id": "p", "kind": "llm", "enabled": True, **SOLAR}],
        },
        backend_factory=lambda configuration: build_llm_backend(
            configuration, credential_loader=lambda: "fixture", client=client
        ),
        receipt_signer=GateReceiptSigner(secret=b"r" * 32, clock=lambda: now),
    )
    question: dict[str, Any] = (
        {"input": f"question {PRIVATE}"}
        if route == "/v1/responses"
        else {"messages": [{"role": "user", "content": f"question {PRIVATE}"}]}
    )
    caplog.set_level(logging.INFO)
    with gateway(tmp_path, GLOBAL) as (http, _calls, recording):
        monkeypatch.setattr(recording, "invoke", real.invoke)
        response = http.post(
            route,
            headers={"Authorization": f"Bearer {TEST_RAW_CREDENTIAL}"},
            json={"model": "text-model", "stream": stream, **question},
        )
    assert PRIVATE not in caplog.text
    assert PRIVATE not in response.text
    lines = [r.getMessage() for r in caplog.records if "stream_failure" in r.getMessage()]
    return response, lines


def stream_error(response: httpx.Response) -> dict[str, Any]:
    events = [
        json.loads(line[5:])
        for line in response.text.splitlines()
        if line.startswith("data:") and line[5:].strip() != "[DONE]"
    ]
    errors = [event["error"] for event in events if event.get("error")]
    assert len(errors) == 1
    assert not any(str(e.get("type")).startswith("response.incomplete") for e in events)
    assert "[DONE]" not in response.text
    return errors[0]


@pytest.mark.parametrize("message", [{}, {"content": None}, {"content": ""}])
@pytest.mark.parametrize("route", ROUTES)
def test_answer_lost_to_the_output_limit_is_a_named_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    message: dict[str, Any],
) -> None:
    response, _lines = ask(
        tmp_path, monkeypatch, caplog, message, "length", route=route, stream=False
    )
    assert response.status_code == 502
    error = response.json()["error"]
    assert (error["code"], error["message"]) == (LIMIT, LIMIT_MESSAGE)


@pytest.mark.parametrize("message", [{}, {"content": None}, {"content": ""}])
@pytest.mark.parametrize("route", ROUTES)
def test_streamed_answer_lost_to_the_output_limit_is_a_named_error_and_logged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    message: dict[str, Any],
) -> None:
    response, lines = ask(
        tmp_path, monkeypatch, caplog, message, "length", route=route, stream=True
    )
    assert response.status_code == 200
    assert stream_error(response) == {"code": LIMIT, "message": LIMIT_MESSAGE}
    assert len(lines) == 1
    assert lines[0].endswith(f" model=text-model error={LIMIT}")
    assert lines[0].partition("request_id='")[2].partition("'")[0]


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("route", ROUTES)
def test_empty_answer_for_another_reason_is_still_malformed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    stream: bool,
) -> None:
    response, lines = ask(
        tmp_path, monkeypatch, caplog, {"content": None}, "stop", route=route, stream=stream
    )
    error = stream_error(response) if stream else response.json()["error"]
    assert error["code"] == MALFORMED
    assert [line.rpartition("error=")[2] for line in lines] == ([MALFORMED] if stream else [])


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("message", [{"content": "partial"}, {"tool_calls": [CALL]}])
def test_partial_answer_is_still_returned_as_cut_short(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    message: dict[str, Any],
    route: str,
    stream: bool,
) -> None:
    response, lines = ask(
        tmp_path, monkeypatch, caplog, message, "length", route=route, stream=stream
    )
    assert response.status_code == 200
    assert ("partial" if "content" in message else "find") in response.text
    marker = "max_output_tokens" if route == "/v1/responses" else '"finish_reason":"length"'
    assert marker in response.text.replace(": ", ":")
    assert "error" not in response.text.replace('"error":null', "")
    assert lines == []
