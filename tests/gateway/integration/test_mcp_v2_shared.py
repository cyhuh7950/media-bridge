"""Fixtures and the loopback Bridge that consumers of interop v2 verify against."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

from media_bridge.contracts_v2 import InteropV2Request, InteropV2Result, provider_call_allowed
from media_bridge.mcp_v2_server import schema_digest

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests/contracts_v2/fixtures"


def load(name: str) -> dict[str, object]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_shared_fixtures_match_the_published_contract() -> None:
    request = InteropV2Request.model_validate(load("eoul-request.json"))
    result = InteropV2Result.model_validate(load("eoul-prepared.json"))

    assert result.status == "PREPARED" and provider_call_allowed(result)
    assert result.idempotency_key == request.idempotency_key
    assert result.asset_digests == [request.assets[0].digest]
    assert result.prepared_marker is not None
    assert result.prepared_marker.schema_digest == "sha256:" + schema_digest()


def test_mock_bridge_serves_loopback_with_the_given_credential() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    credential = "mbc_qa-client.not-a-real-secret"
    process = subprocess.Popen(  # noqa: S603 - fixed local script and arguments
        [sys.executable, "-B", "scripts/qa/serve_v2_mock_bridge.py", "--port", str(port)],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        assert process.stdin is not None
        process.stdin.write(credential + "\n")
        process.stdin.close()
        response = _call(f"http://127.0.0.1:{port}/mcp/v2", credential, load("eoul-request.json"))
        assert response.status_code == 200, response.text
        assert response.json()["result"]["structuredContent"]["status"] == "PREPARED"
    finally:
        process.terminate()
        assert process.stdout is not None
        output = process.stdout.read()
        process.wait(timeout=10)
    assert credential not in output


def _call(url: str, credential: str, arguments: dict[str, object]) -> httpx.Response:
    deadline = time.monotonic() + 60
    while True:
        try:
            return httpx.post(
                url,
                headers={
                    "accept": "application/json, text/event-stream",
                    "authorization": f"Bearer {credential}",
                },
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": "prepare_for_model", "arguments": arguments},
                },
                timeout=10,
                trust_env=False,
            )
        except httpx.ConnectError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)
