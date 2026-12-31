"""Temperature, reasoning and include, in the form OmniRoute sends them to /v1/responses."""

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

ENCRYPTED = "reasoning.encrypted_content"
OMNIROUTE = {
    "temperature": 0.2,
    "reasoning": {"effort": "high", "summary": "auto"},
    "include": [ENCRYPTED],
    "store": False,
}
SOLAR = {
    "catalog_id": "upstage-solar",
    "protocol": "openai-chat-completions",
    "endpoint": "https://api.upstage.ai/v1",
    "model_id": "solar-pro4",
}
OPENAI_RESPONSES = {
    "catalog_id": "openai",
    "protocol": "openai-responses",
    "endpoint": "https://api.openai.com/v1",
    "model_id": "gpt-5.1",
}
OPENAI_CHAT = {**OPENAI_RESPONSES, "protocol": "openai-chat-completions"}
GEMINI = {
    "catalog_id": "gemini",
    "protocol": "gemini-generate-content",
    "endpoint": "https://generativelanguage.googleapis.com/v1beta/models",
    "model_id": "gemini-2.5-flash",
}


def answer(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/responses"):
        return httpx.Response(200, json={"output_text": "ok"})
    if json.loads(request.content).get("stream"):
        frames = [
            {"choices": [{"index": 0, "delta": {"reasoning": "thinking"}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"content": "ok"}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        text = "".join(f"data: {json.dumps(frame)}\n\n" for frame in frames)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=(text + "data: [DONE]\n\n").encode(),
        )
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": "ok", "reasoning": "thinking"},
                           "finish_reason": "stop"}]},
    )


def ask(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    body: dict[str, Any],
    *,
    provider: dict[str, str] = SOLAR,
    route: str = "/v1/responses",
) -> tuple[httpx.Response, list[dict[str, Any]]]:
    """Return the gateway's answer and every request that reached the provider."""

    sent: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return answer(request)

    now = datetime(2026, 8, 24, tzinfo=UTC).timestamp()
    monkeypatch.setattr(downstream_module.time, "time", lambda: now)
    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    real = ProviderResponsesDownstream(
        snapshot={
            "registry": {"models": [{"id": "text-model", "provider_id": "p", "aliases": []}]},
            "providers": [{"id": "p", "kind": "llm", "enabled": True, **provider}],
        },
        backend_factory=lambda configuration: build_llm_backend(
            configuration, credential_loader=lambda: "fixture", client=client
        ),
        receipt_signer=GateReceiptSigner(secret=b"r" * 32, clock=lambda: now),
    )
    question = (
        {"input": "hello"}
        if route == "/v1/responses"
        else {"messages": [{"role": "user", "content": "hello"}]}
    )
    with gateway(tmp_path, GLOBAL) as (http, _calls, recording):
        monkeypatch.setattr(recording, "invoke", real.invoke)
        response = http.post(
            route,
            headers={"Authorization": f"Bearer {TEST_RAW_CREDENTIAL}"},
            json={"model": "text-model", **question, **body},
        )
    return response, sent


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("route", ["/v1/responses", "/v1/chat/completions"])
def test_omniroute_request_reaches_solar_with_its_temperature_and_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: str, stream: bool
) -> None:
    response, sent = ask(tmp_path, monkeypatch, {**OMNIROUTE, "stream": stream}, route=route)

    assert response.status_code == 200
    assert "ok" in response.text
    assert "thinking" not in response.text
    assert len(sent) == 1
    assert sent[0]["temperature"] == 0.2
    assert sent[0]["reasoning_effort"] == "high"
    assert not {"reasoning", "include", "store"} & set(sent[0])


@pytest.mark.parametrize("temperature", [0, 1, 0.7, 2])
def test_every_temperature_solar_documents_is_passed_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, temperature: float
) -> None:
    response, sent = ask(tmp_path, monkeypatch, {"temperature": temperature})
    assert response.status_code == 200
    assert sent[0]["temperature"] == temperature


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"temperature": None, "reasoning": None, "include": None},
        {"reasoning": {"effort": None, "summary": None}, "include": []},
        {"reasoning": {"summary": "detailed"}, "include": [ENCRYPTED]},
    ],
)
def test_unset_options_leave_the_provider_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: dict[str, Any]
) -> None:
    response, sent = ask(tmp_path, monkeypatch, body)
    assert response.status_code == 200
    assert not {"temperature", "reasoning_effort"} & set(sent[0])


def test_the_same_effort_in_both_places_is_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = {"reasoning_effort": "low", "reasoning": {"effort": "low"}}
    response, sent = ask(tmp_path, monkeypatch, body)
    assert response.status_code == 200
    assert sent[0]["reasoning_effort"] == "low"


def test_reasoning_effort_takes_each_providers_own_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = {"reasoning": {"effort": "medium", "summary": "auto"}, "include": [ENCRYPTED]}
    response, sent = ask(tmp_path, monkeypatch, body, provider=OPENAI_RESPONSES)
    assert response.status_code == 200
    assert sent[0]["reasoning"] == {"effort": "medium"}
    assert "include" not in sent[0]


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        ({"temperature": -0.1}, "temperature"),
        ({"temperature": 2.1}, "temperature"),
        ({"temperature": True}, "temperature"),
        ({"temperature": "0.2"}, "temperature"),
        ({"reasoning": "high"}, "reasoning"),
        ({"reasoning": {"effort": "xhigh"}}, "reasoning.effort"),
        ({"reasoning": {"effort": ["high"]}}, "reasoning.effort"),
        ({"reasoning": {"summary": "everything"}}, "reasoning.summary"),
        ({"reasoning": {"mode": "x"}}, "reasoning.mode"),
        (
            {"reasoning_effort": "low", "reasoning": {"effort": "high"}},
            "reasoning.effort,reasoning_effort",
        ),
        ({"include": ENCRYPTED}, "include"),
        ({"include": [ENCRYPTED, "file_search_call.results"]}, "include"),
        ({"include": [{}]}, "include"),
    ],
)
def test_wrong_values_are_named_and_never_reach_the_provider(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    body: dict[str, Any],
    fields: str,
) -> None:
    caplog.set_level(logging.INFO)
    response, sent = ask(tmp_path, monkeypatch, body)
    assert response.status_code == 400
    assert sent == []
    assert refused(caplog) == [fields]


@pytest.mark.parametrize("provider", [OPENAI_RESPONSES, OPENAI_CHAT, GEMINI])
def test_temperature_is_refused_where_support_is_not_verified(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    provider: dict[str, str],
) -> None:
    caplog.set_level(logging.INFO)
    response, sent = ask(tmp_path, monkeypatch, {"temperature": 0.2}, provider=provider)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "downstream_options_unsupported"
    assert sent == []
    assert refused(caplog) == ["temperature"]


def refused(caplog: pytest.LogCaptureFixture) -> list[str]:
    lines = [record.getMessage() for record in caplog.records]
    return [line.partition("fields=")[2] for line in lines if "rejected_fields" in line]
