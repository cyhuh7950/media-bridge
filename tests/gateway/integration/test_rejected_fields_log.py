"""A refused request leaves the names of the refused fields in the log, never their values."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from media_bridge.llm_backends import ProviderChatError
from media_bridge.openai_chat import responses_input_to_chat
from media_bridge.receipts import GateReceiptSigner
from media_bridge_gateway import downstream as downstream_module
from media_bridge_gateway.downstream import ProviderResponsesDownstream
from tests.gateway.helpers import TEST_RAW_CREDENTIAL
from tests.gateway.integration.test_direct_media_policy import GLOBAL, gateway

PRIVATE = "do-not-log-this"
OPTIONS_REFUSED = {
    "error": {
        "message": "Text generation options are invalid or unsupported.",
        "type": "media_bridge_error",
        "code": "downstream_payload_invalid",
    }
}


class ChatBackend:
    supports_chat = True
    model_read_timeout = None

    async def generate_chat(self, *, input_value: Any, options: Any, stream: bool) -> Any:
        responses_input_to_chat(input_value)
        raise AssertionError("a refused request reached the provider")


def ask(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    body: dict[str, Any],
    backend: Any = None,
) -> tuple[httpx.Response, list[str]]:
    now = datetime(2026, 8, 24, tzinfo=UTC).timestamp()
    monkeypatch.setattr(downstream_module.time, "time", lambda: now)
    real = ProviderResponsesDownstream(
        backend=backend or ChatBackend(),
        model="text-model",
        receipt_signer=GateReceiptSigner(secret=b"r" * 32, clock=lambda: now),
    )
    caplog.set_level(logging.INFO)
    with gateway(tmp_path, GLOBAL) as (client, _calls, recording):
        monkeypatch.setattr(recording, "invoke", real.invoke)
        response = client.post(
            "/v1/responses",
            headers={"Authorization": f"Bearer {TEST_RAW_CREDENTIAL}"},
            json={"model": "text-model", "input": f"question {PRIVATE}", **body},
        )
    lines = [r.getMessage() for r in caplog.records if "rejected_fields" in r.getMessage()]
    assert PRIVATE not in caplog.text
    return response, lines


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        ({"temperature": PRIVATE}, "temperature"),
        ({"top_p": 1, "metadata": {"a": PRIVATE}}, "metadata,top_p"),
        ({"include": [PRIVATE]}, "include"),
        ({"reasoning": {"effort": "low", "summary": PRIVATE}}, "reasoning.summary"),
        ({"instructions": [PRIVATE]}, "instructions"),
        ({"max_output_tokens": 0}, "max_output_tokens"),
        ({"text": {"verbosity": PRIVATE}}, "text.verbosity"),
        ({"text": {"format": {"type": PRIVATE}}}, "text.format"),
        ({"text": PRIVATE}, "text"),
        ({"store": True}, "store"),
        ({"stream": PRIVATE}, "stream"),
        ({"tools": []}, "tools"),
        ({"tools": [{"type": PRIVATE}]}, "tools"),
        ({"tools": [{"type": "function", "function": {"name": 1}}]}, "tools"),
        ({"tool_choice": PRIVATE}, "tool_choice"),
        ({"tool_choice": {"type": "function", "name": PRIVATE}}, "tool_choice"),
        ({"parallel_tool_calls": PRIVATE}, "parallel_tool_calls"),
        ({"stream_options": {"include_usage": PRIVATE}}, "stream_options"),
    ],
)
def test_refused_option_is_named_and_the_answer_is_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    body: dict[str, Any],
    fields: str,
) -> None:
    response, lines = ask(tmp_path, monkeypatch, caplog, body)

    assert (response.status_code, response.json()) == (400, OPTIONS_REFUSED)
    assert len(lines) == 1
    assert lines[0].endswith(f" model=text-model fields={fields}")
    request_id = lines[0].partition("request_id='")[2].partition("'")[0]
    assert request_id
    failures = [r.getMessage() for r in caplog.records if "gateway_failure" in r.getMessage()]
    assert all(f"request_id='{request_id}'" in line for line in failures)


def test_names_chosen_by_the_caller_cannot_carry_text_or_fill_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    body: dict[str, Any] = {PRIVATE: 1, "line\nbreak": 1, "x" * 41: 1, "Bearer abc": 1}
    response, lines = ask(tmp_path, monkeypatch, caplog, {**body, "top_p": 1})
    assert response.status_code == 400
    assert lines[0].endswith(" fields=other,top_p")

    caplog.clear()
    second = tmp_path / "second"
    second.mkdir()
    many = {f"field_{n:03}": 1 for n in range(500)}
    _response, lines = ask(second, monkeypatch, caplog, many)
    assert len(lines[0].partition("fields=")[2].split(",")) == 20


class PlainBackend:
    async def analyze(self, *, context: str, user_request: str) -> Any:
        raise AssertionError("a refused request reached the provider")


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        ({"parallel_tool_calls": False, "instructions": PRIVATE}, "parallel_tool_calls"),
        ({"instructions": PRIVATE, "store": False}, "instructions,store"),
    ],
)
def test_option_the_provider_cannot_keep_is_named(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    body: dict[str, Any],
    fields: str,
) -> None:
    response, lines = ask(tmp_path, monkeypatch, caplog, body, PlainBackend())

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "downstream_options_unsupported"
    assert [line.partition("fields=")[2] for line in lines] == [fields]


class StoreRefusingBackend(ChatBackend):
    async def generate_chat(self, *, input_value: Any, options: Any, stream: bool) -> Any:
        raise ProviderChatError("unsupported_options")


def test_store_the_provider_cannot_honour_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    response, lines = ask(
        tmp_path, monkeypatch, caplog, {"store": False}, StoreRefusingBackend()
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "downstream_unsupported_options"
    assert [line.partition("fields=")[2] for line in lines] == ["store"]


def test_malformed_conversation_names_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    call = {"type": "function_call", "call_id": "c", "name": PRIVATE, "arguments": "{}"}
    user = {"role": "user", "content": "hello"}
    response, lines = ask(tmp_path, monkeypatch, caplog, {"input": [call, user]})

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "Text conversation is invalid."
    assert [line.partition("fields=")[2] for line in lines] == ["input"]


def test_wrong_reasoning_effort_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    response, lines = ask(tmp_path, monkeypatch, caplog, {"reasoning_effort": PRIVATE})

    assert response.status_code == 400
    assert response.json()["error"] == {
        "message": "Responses request is invalid.",
        "type": "media_bridge_error",
        "code": "invalid_request",
    }
    assert [line.partition("fields=")[2] for line in lines] == ["reasoning_effort"]
