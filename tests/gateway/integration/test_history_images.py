"""Chat clients resend the whole conversation, so images in earlier turns must work too."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from media_bridge.backends import BackendStatus, OcrResult
from tests.gateway.helpers import TEST_RAW_CREDENTIAL, image_uri
from tests.gateway.integration.test_direct_media_policy import (
    GLOBAL,
    KR,
    declared,
    gateway,
)
from tests.gateway.integration.test_image_input_limits import SequenceOcr
from tests.gateway.integration.test_responses_transaction import _pdf, _subject, _transaction

ROUTES = pytest.mark.parametrize("route", ["/v1/chat/completions", "/v1/responses"])
Turn = tuple[str, str, int]


def conversation(route: str, turns: list[Turn]) -> dict[str, Any]:
    chat = route == "/v1/chat/completions"
    messages: list[dict[str, Any]] = []
    for role, text, images in turns:
        if chat:
            image: dict[str, Any] = {"type": "image_url", "image_url": {"url": image_uri()}}
            part = {"type": "text", "text": text}
        else:
            image = {"type": "input_image", "image_url": image_uri()}
            part = {"type": "output_text" if role == "assistant" else "input_text", "text": text}
        messages.append({"role": role, "content": [part, *[image] * images]})
    return {"model": "text-model", "messages" if chat else "input": messages}


def post(
    client: TestClient, route: str, body: dict[str, Any], policy: list[tuple[str, str]]
) -> httpx.Response:
    headers = [("Authorization", f"Bearer {TEST_RAW_CREDENTIAL}"), *policy]
    return client.post(route, headers=headers, json=body)


def sent_turns(payload: dict[str, Any]) -> list[tuple[str, str]]:
    return [
        (item["role"], "\n".join(part["text"] for part in item["content"]))
        for item in payload["input"]
    ]


@ROUTES
def test_earlier_image_becomes_text_where_it_stood(tmp_path: Path, route: str) -> None:
    turns = [("user", "What is it?", 1), ("assistant", "An error", 0), ("user", "Fix it", 0)]
    with gateway(tmp_path, GLOBAL) as (client, calls, downstream):
        response = post(client, route, conversation(route, turns), declared("GLOBAL"))

    assert response.status_code == 200, response.text
    assert calls == ["api.upstage.test", "api.anthropic.test"]
    payload = downstream.requests[0].payload
    assert sent_turns(payload) == [
        ("user", "What is it?\n\n[Media 1 OCR]\nERROR 104\n\n[Media 1 Vision]\nA blue sky"),
        ("assistant", "An error"),
        ("user", "Fix it"),
    ]
    assert "data:image" not in json.dumps(payload)


@ROUTES
@pytest.mark.parametrize(
    ("settings", "policy"),
    [(GLOBAL, []), (GLOBAL, declared("KR")), (KR, declared("GLOBAL"))],
    ids=["undeclared", "kr-only-request", "kr-only-bridge"],
)
def test_denied_earlier_image_never_leaves_the_bridge(
    tmp_path: Path, route: str, settings: Any, policy: list[tuple[str, str]]
) -> None:
    turns = [("user", "What is it?", 1), ("assistant", "An error", 0), ("user", "Fix it", 0)]
    with gateway(tmp_path, settings) as (client, calls, downstream):
        response = post(client, route, conversation(route, turns), policy)

    assert (calls, downstream.requests) == ([], [])
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "media_policy_denied"


@pytest.mark.asyncio
async def test_each_image_stays_in_its_own_turn(tmp_path: Path) -> None:
    ocr = SequenceOcr()
    transaction, downstream = _transaction(tmp_path, ocr=ocr)
    turns = [("user", "One", 1), ("assistant", "Seen", 0), ("user", "Two", 2)]

    result = await transaction.invoke(conversation("/v1/responses", turns), subject=_subject())

    assert result.status == "completed", result.error
    first, answer, last = (text for _, text in sent_turns(downstream.requests[0].payload))
    assert (first.count("OCR]"), answer, last.count("OCR]")) == (1, "Seen", 2)
    texts = [name for name in ("TEXT-1", "TEXT-2", "TEXT-3") if name in first]
    assert len(ocr.calls) == 3 and len(texts) == 1
    assert texts[0] not in last


@pytest.mark.asyncio
async def test_new_image_keeps_the_earlier_text_turns(tmp_path: Path) -> None:
    transaction, downstream = _transaction(tmp_path)
    turns = [("user", "My name is Kim", 0), ("assistant", "Hello", 0), ("user", "And this?", 1)]

    result = await transaction.invoke(conversation("/v1/responses", turns), subject=_subject())

    assert result.status == "completed", result.error
    sent = sent_turns(downstream.requests[0].payload)
    assert sent[:2] == [("user", "My name is Kim"), ("assistant", "Hello")]
    assert sent[2][1].startswith("And this?\n\n[Media 1 OCR]")


@pytest.mark.asyncio
async def test_tool_round_trip_after_an_image_is_kept(tmp_path: Path) -> None:
    transaction, downstream = _transaction(tmp_path)
    body = conversation("/v1/responses", [("user", "Look", 1)])
    tools = [
        {"type": "function_call", "call_id": "call-1", "name": "lookup", "arguments": "{}"},
        {"type": "function_call_output", "call_id": "call-1", "output": "value=42"},
    ]
    body["input"] += [*tools, {"role": "user", "content": "Next?"}]

    result = await transaction.invoke(body, subject=_subject())

    assert result.status == "completed", result.error
    sent = downstream.requests[0].payload["input"]
    assert "ERROR 104" in json.dumps(sent[0])
    assert sent[1:] == [*tools, {"role": "user", "content": "Next?"}]


class FailingOcr:
    async def extract(self, **_kwargs: Any) -> OcrResult:
        return OcrResult(BackendStatus.FAILURE, error_code="timeout")


@pytest.mark.asyncio
async def test_unreadable_earlier_image_stops_the_request(tmp_path: Path) -> None:
    transaction, downstream = _transaction(tmp_path, ocr=FailingOcr())
    turns = [("user", "One", 1), ("assistant", "Seen", 0), ("user", "Next", 0)]

    result = await transaction.invoke(conversation("/v1/responses", turns), subject=_subject())

    assert result.error is not None and result.error.code == "ocr_failed"
    assert downstream.requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize(("latest", "status"), [(16, "completed"), (17, "blocked")])
async def test_image_limit_covers_the_whole_conversation(
    tmp_path: Path, latest: int, status: str
) -> None:
    ocr = SequenceOcr()
    transaction, _ = _transaction(tmp_path, ocr=ocr)
    turns = [("user", "One", 16), ("assistant", "Seen", 0), ("user", "Two", latest)]

    result = await transaction.invoke(conversation("/v1/responses", turns), subject=_subject())

    assert result.status == status
    assert len(ocr.calls) == (32 if status == "completed" else 0)


@pytest.mark.asyncio
async def test_earlier_image_is_refused_with_stored_state(tmp_path: Path) -> None:
    # A stored state replaces earlier turns, so an image there would vanish unnoticed.
    ocr = SequenceOcr()
    transaction, downstream = _transaction(tmp_path, ocr=ocr)
    first = {"model": "text-model", "input": "Hello"}
    assert (await transaction.invoke(first, subject=_subject())).status == "completed"
    body = conversation("/v1/responses", [("user", "One", 1), ("user", "Next", 0)])
    body["previous_response_id"] = "resp_gateway"

    result = await transaction.invoke(body, subject=_subject())

    assert result.error is not None and result.error.code == "unsafe_history_media"
    assert (len(ocr.calls), len(downstream.requests)) == (0, 1)


@pytest.mark.asyncio
async def test_earlier_pdf_becomes_text(tmp_path: Path) -> None:
    transaction, downstream = _transaction(tmp_path)
    uri = "data:application/pdf;base64," + base64.b64encode(_pdf()).decode()
    body = conversation("/v1/responses", [("user", "Read", 0), ("user", "Next", 0)])
    body["input"][0]["content"].append({"type": "input_file", "file_data": uri})

    result = await transaction.invoke(body, subject=_subject())

    assert result.status == "completed", result.error
    sent = sent_turns(downstream.requests[0].payload)
    assert sent == [("user", "Read\n\n[Media 1 page 1 OCR]\nERROR 104"), ("user", "Next")]
