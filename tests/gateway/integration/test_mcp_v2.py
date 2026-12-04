from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from starlette.testclient import TestClient

from media_bridge.mcp_v2_server import schema_digest
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.gateway.helpers import TEST_RAW_CREDENTIAL, build_test_runtime

V2 = "media-bridge-interop/v2"
BASE_URL = "http://127.0.0.1:8001"


def gateway_app(tmp_path: Path, **kwargs: Any) -> Any:
    runtime, _downstream, asset_store = build_test_runtime(tmp_path)
    return build_gateway_app(
        runtime=runtime,
        asset_store=asset_store,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
        ),
        **kwargs,
    )


def rpc(
    client: TestClient,
    path: str,
    method: str,
    params: dict[str, Any],
    *,
    authorization: str | None = f"Bearer {TEST_RAW_CREDENTIAL}",
) -> Any:
    # The same headers and call order Eoul sends: no notifications/initialized.
    headers = {
        "accept": "application/json, text/event-stream",
        "content-type": "application/json",
        "MCP-Protocol-Version": "2025-03-26",
    }
    if authorization:
        headers["authorization"] = authorization
    return client.post(
        path,
        headers=headers,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
    )


def initialize(client: TestClient, path: str) -> Any:
    return rpc(
        client,
        path,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "eoul-gateway", "version": "0.0.0"},
        },
    )


def tool_names(client: TestClient, path: str) -> list[str]:
    response = rpc(client, path, "tools/list", {})
    assert response.status_code == 200, response.text
    return [tool["name"] for tool in response.json()["result"]["tools"]]


def test_v2_initialize_advertises_interop_contract(tmp_path: Path) -> None:
    with TestClient(gateway_app(tmp_path), base_url=BASE_URL) as client:
        response = initialize(client, "/mcp/v2")
        assert response.status_code == 200, response.text
        meta = response.json()["result"]["capabilities"]["experimental"][V2]
        assert meta == {"versions": [V2], "schema_digest": schema_digest()}
        assert re.fullmatch(r"[0-9a-f]{64}", meta["schema_digest"])
        assert tool_names(client, "/mcp/v2") == ["prepare_for_model"]


def test_v2_requires_credential(tmp_path: Path) -> None:
    with TestClient(gateway_app(tmp_path), base_url=BASE_URL) as client:
        response = rpc(client, "/mcp/v2", "tools/list", {}, authorization=None)
        assert response.status_code == 401


def test_v1_mcp_keeps_its_three_tools(tmp_path: Path) -> None:
    with TestClient(gateway_app(tmp_path), base_url=BASE_URL) as client:
        assert tool_names(client, "/mcp/v2") == ["prepare_for_model"]
        assert sorted(tool_names(client, "/mcp")) == [
            "analyze_error_image",
            "extract_image_context",
            "prepare_for_model",
        ]
        v1 = initialize(client, "/mcp").json()["result"]["capabilities"]
        assert V2 not in (v1.get("experimental") or {})


def test_v2_accepts_only_listed_hosts(tmp_path: Path) -> None:
    app = gateway_app(tmp_path, v2_allowed_hosts=("bridge.example.test",))
    with TestClient(app, base_url="http://bridge.example.test") as client:
        assert tool_names(client, "/mcp/v2") == ["prepare_for_model"]
    with TestClient(gateway_app(tmp_path), base_url="http://bridge.example.test") as client:
        assert rpc(client, "/mcp/v2", "tools/list", {}).status_code == 421
