"""Media sent straight to /v1 obeys the same region and security policy as prepare."""

from __future__ import annotations

import base64
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from media_bridge.backends import AnthropicVisionBackend, UpstageOcrBackend
from media_bridge.media_policy import V2Settings
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.gateway.helpers import (
    TEST_RAW_CREDENTIAL,
    RecordingDownstream,
    build_test_runtime,
    image_uri,
)

GLOBAL = V2Settings("GLOBAL", "INTERNAL")
KR = V2Settings("KR", "INTERNAL")


@contextmanager
def gateway(
    tmp_path: Path, settings: V2Settings | None
) -> Iterator[tuple[TestClient, list[str], RecordingDownstream]]:
    calls: list[str] = []

    async def provider(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "api.anthropic.test":
            return httpx.Response(200, json={"content": [{"type": "text", "text": "A blue sky"}]})
        return httpx.Response(200, json={"text": "ERROR 104"})

    http = httpx.AsyncClient(transport=httpx.MockTransport(provider))
    runtime, downstream, assets = build_test_runtime(
        tmp_path,
        ocr=UpstageOcrBackend(
            endpoint="https://api.upstage.test/v1",
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=http,
        ),
        vision=AnthropicVisionBackend(
            endpoint="https://api.anthropic.test/v1",
            model="synthetic",
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=http,
        ),
    )
    app = build_gateway_app(
        runtime=runtime,
        asset_store=assets,
        v2_settings=settings,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
        ),
    )
    # The v1 MCP server on this app accepts only loopback hosts.
    with TestClient(app, base_url="http://127.0.0.1:8001") as client:
        yield client, calls, downstream


def send(
    client: TestClient,
    route: str,
    policy: list[tuple[str, str]],
    *,
    image: bool = True,
    stream: bool = False,
) -> httpx.Response:
    uri = image_uri()
    if route == "/v1/responses":
        part: dict[str, Any] = {"type": "input_image", "image_url": uri}
        content = [{"type": "input_text", "text": "What is it?"}, *([part] if image else [])]
        body: dict[str, Any] = {
            "model": "text-model",
            "input": [{"role": "user", "content": content}],
        }
    else:
        part = {"type": "image_url", "image_url": {"url": uri}}
        content = [{"type": "text", "text": "What is it?"}, *([part] if image else [])]
        body = {"model": "text-model", "messages": [{"role": "user", "content": content}]}
    if stream:
        body["stream"] = True
    headers = [("Authorization", f"Bearer {TEST_RAW_CREDENTIAL}"), *policy]
    return client.post(route, headers=headers, json=body)


def declared(region: str, grade: str = "INTERNAL") -> list[tuple[str, str]]:
    return [("X-Media-Bridge-Region", region), ("X-Media-Bridge-Security-Grade", grade)]


ROUTES = pytest.mark.parametrize("route", ["/v1/chat/completions", "/v1/responses"])


@ROUTES
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("grade", ["PUBLIC", "INTERNAL"])
def test_allowed_global_image_is_read_and_described(
    tmp_path: Path, route: str, grade: str, stream: bool
) -> None:
    with gateway(tmp_path, GLOBAL) as (client, calls, downstream):
        downstream.stream_release.set()
        response = send(client, route, declared("GLOBAL", grade), stream=stream)

    assert response.status_code == 200, response.text
    assert calls == ["api.upstage.test", "api.anthropic.test"]
    assert len(downstream.requests) == 1
    assert "A blue sky" in str(downstream.requests[0].payload)


@ROUTES
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize(
    ("settings", "policy"),
    [
        pytest.param(GLOBAL, declared("KR"), id="kr-only-request"),
        pytest.param(KR, declared("GLOBAL"), id="kr-only-bridge"),
        pytest.param(GLOBAL, declared("GLOBAL", "CONFIDENTIAL"), id="confidential"),
        pytest.param(GLOBAL, declared("GLOBAL", "RESTRICTED"), id="restricted"),
        pytest.param(GLOBAL, declared("GLOBAL", "unknown"), id="unknown-grade"),
        pytest.param(GLOBAL, declared("global"), id="other-spelling"),
        pytest.param(GLOBAL, [], id="undeclared"),
        pytest.param(GLOBAL, declared("GLOBAL")[:1], id="no-grade"),
        pytest.param(GLOBAL, declared("GLOBAL")[1:], id="no-region"),
        pytest.param(GLOBAL, declared("GLOBAL") + declared("KR"), id="contradicting"),
        pytest.param(V2Settings(None, None), declared("GLOBAL"), id="bridge-unset"),
        pytest.param(None, declared("GLOBAL"), id="bridge-not-configured"),
    ],
)
def test_denied_image_never_leaves_the_bridge(
    tmp_path: Path,
    route: str,
    stream: bool,
    settings: V2Settings | None,
    policy: list[tuple[str, str]],
) -> None:
    with gateway(tmp_path, settings) as (client, calls, downstream):
        response = send(client, route, policy, stream=stream)

    assert (calls, downstream.requests) == ([], [])
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "media_policy_denied"


@pytest.mark.parametrize("policy", [[], declared("KR")], ids=["undeclared", "kr-only-request"])
def test_denied_pdf_never_leaves_the_bridge(
    tmp_path: Path, policy: list[tuple[str, str]]
) -> None:
    pdf = base64.b64encode(b"%PDF-1.4\n%%EOF").decode()
    part = {"type": "input_file", "file_data": f"data:application/pdf;base64,{pdf}"}
    body = {"model": "text-model", "input": [{"role": "user", "content": [part]}]}
    with gateway(tmp_path, GLOBAL) as (client, calls, downstream):
        headers = [("Authorization", f"Bearer {TEST_RAW_CREDENTIAL}"), *policy]
        response = client.post("/v1/responses", headers=headers, json=body)

    assert (calls, downstream.requests) == ([], [])
    assert response.status_code == 403


@ROUTES
def test_text_requests_need_no_media_policy(tmp_path: Path, route: str) -> None:
    with gateway(tmp_path, None) as (client, calls, downstream):
        response = send(client, route, [], image=False)

    assert response.status_code == 200
    assert calls == []
    assert len(downstream.requests) == 1
