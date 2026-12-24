"""/v1/prepare and the v1 MCP tools obey the same media policy as the direct /v1 routes."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from media_bridge.media_policy import V2Settings
from tests.gateway.helpers import TEST_RAW_CREDENTIAL, png_bytes
from tests.gateway.integration.test_direct_media_policy import GLOBAL, KR, declared, gateway

IMAGE = {
    "type": "media",
    "media_type": "image",
    "source": {"kind": "base64", "data": base64.b64encode(png_bytes()).decode()},
}
PDF = {
    "type": "media",
    "media_type": "pdf",
    "source": {"kind": "base64", "data": base64.b64encode(b"%PDF-1.4\n%%EOF").decode()},
}
TEXT = {"type": "text", "text": "What is it?"}
TOOLS: dict[str, dict[str, Any]] = {
    "prepare_for_model": {"target": {"registry_id": "text-model"}},
    "extract_image_context": {},
    "analyze_error_image": {"user_request": "What is it?"},
}
DENIED = pytest.mark.parametrize(
    ("settings", "policy"),
    [
        pytest.param(GLOBAL, declared("KR"), id="kr-only-request"),
        pytest.param(KR, declared("GLOBAL"), id="kr-only-bridge"),
        pytest.param(GLOBAL, declared("GLOBAL", "CONFIDENTIAL"), id="confidential"),
        pytest.param(GLOBAL, [], id="undeclared"),
        pytest.param(GLOBAL, declared("GLOBAL")[:1], id="no-grade"),
        pytest.param(GLOBAL, declared("GLOBAL")[1:], id="no-region"),
        pytest.param(GLOBAL, declared("GLOBAL") + declared("KR"), id="contradicting"),
        pytest.param(None, declared("GLOBAL"), id="bridge-not-configured"),
    ],
)
MEDIA = pytest.mark.parametrize("part", [IMAGE, PDF], ids=["image", "pdf"])


def prepare(
    client: TestClient, policy: list[tuple[str, str]], *parts: dict[str, Any]
) -> httpx.Response:
    return client.post(
        "/v1/prepare",
        headers=[("Authorization", f"Bearer {TEST_RAW_CREDENTIAL}"), *policy],
        json={"content": [TEXT, *parts], "target": {"registry_id": "text-model"}},
    )


def call_tool(
    client: TestClient, tool: str, policy: list[tuple[str, str]], *parts: dict[str, Any]
) -> dict[str, Any]:
    response = client.post(
        "/mcp",
        headers=[
            ("Authorization", f"Bearer {TEST_RAW_CREDENTIAL}"),
            ("Accept", "application/json, text/event-stream"),
            ("MCP-Protocol-Version", "2025-03-26"),
            *policy,
        ],
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": {"content": [TEXT, *parts], **TOOLS[tool]}},
        },
    )
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()["result"]["structuredContent"]
    return result


@DENIED
@MEDIA
def test_prepare_denies_media_before_any_provider(
    tmp_path: Path,
    settings: V2Settings | None,
    policy: list[tuple[str, str]],
    part: dict[str, Any],
) -> None:
    with gateway(tmp_path, settings) as (client, calls, _downstream):
        response = prepare(client, policy, part)

    assert calls == []
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "media_policy_denied"


@DENIED
@MEDIA
@pytest.mark.parametrize("tool", list(TOOLS))
def test_mcp_tools_deny_media_before_any_provider(
    tmp_path: Path,
    tool: str,
    settings: V2Settings | None,
    policy: list[tuple[str, str]],
    part: dict[str, Any],
) -> None:
    with gateway(tmp_path, settings) as (client, calls, _downstream):
        result = call_tool(client, tool, policy, part)

    assert calls == []
    assert result["error"]["code"] == "media_policy_denied"
    assert result["original_image_removed"] is False
    assert (result.get("action") or result["status"]) == "blocked"


@pytest.mark.parametrize("grade", ["PUBLIC", "INTERNAL"])
def test_allowed_image_is_converted(tmp_path: Path, grade: str) -> None:
    policy = declared("GLOBAL", grade)
    with gateway(tmp_path, GLOBAL) as (client, calls, _downstream):
        prepared = prepare(client, policy, IMAGE)
        assert calls == ["api.upstage.test", "api.anthropic.test"]
        through_mcp = call_tool(client, "prepare_for_model", policy, IMAGE)
        extracted = call_tool(client, "extract_image_context", policy, IMAGE)

    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["action"] == through_mcp["action"] == "converted"
    assert "A blue sky" in prepared.json()["sanitized_text"]
    assert extracted["status"] == "converted"


def test_text_needs_no_media_policy(tmp_path: Path) -> None:
    with gateway(tmp_path, None) as (client, calls, _downstream):
        prepared = prepare(client, [])
        through_mcp = call_tool(client, "prepare_for_model", [])

    assert calls == []
    assert prepared.json()["action"] == through_mcp["action"] == "passthrough"
