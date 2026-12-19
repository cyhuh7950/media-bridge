from __future__ import annotations

import hashlib
from pathlib import Path

from starlette.testclient import TestClient

from media_bridge_control.audit import OperationalEventWriter
from media_bridge_control.db import Database
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.events import PersistentGatewayEventSink
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.gateway.helpers import TEST_RAW_CREDENTIAL, build_test_runtime
from tests.gateway.integration.test_mcp_v2 import BASE_URL, rpc
from tests.gateway.integration.test_mcp_v2_prepare import SETTINGS, v2_request


def test_gateway_v2_terminal_event_survives_writer_restart(
    migrated_postgres: str, tmp_path: Path
) -> None:
    marker = "sensitive-request-marker"
    request = v2_request(request_id=marker, trace_id="correlation-trace")
    database = Database(migrated_postgres)
    for index, credential in enumerate((TEST_RAW_CREDENTIAL, "mbc_second-client.synthetic-secret")):
        workspace = tmp_path / str(index)
        workspace.mkdir()
        runtime, _, assets = build_test_runtime(workspace, raw_credential=credential)
        app = build_gateway_app(
            runtime=runtime,
            asset_store=assets,
            rate_limiter=CredentialRouteRateLimiter(
                capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
            ),
            v2_settings=SETTINGS,
            event_sink=PersistentGatewayEventSink(OperationalEventWriter(database)),
        )
        with TestClient(app, base_url=BASE_URL) as client:
            response = rpc(
                client,
                "/mcp/v2",
                "tools/call",
                {"name": "prepare_for_model", "arguments": request},
                authorization=f"Bearer {credential}",
            )
            assert response.status_code == 200
            assert response.json()["result"]["structuredContent"]["status"] == "PREPARED"
    database.close()

    reopened = Database(migrated_postgres)
    try:
        all_events = OperationalEventWriter(reopened).list()
        rows = [row for row in all_events if row["event_type"] == "gateway.prepare_v2"]
        assert len(rows) == 2
        assert {row["tenant_id"] for row in rows} == {
            "client-gateway-client",
            "client-second-client",
        }
        for row in rows:
            assert row["status_code"] == "prepared"
            assert row["policy_version"] == 1
            assert row["canonical_request_digest"] == hashlib.sha256(marker.encode()).hexdigest()
            assert row["trace_digest"] == hashlib.sha256(b"correlation-trace").hexdigest()
        assert marker not in repr(all_events)
        assert TEST_RAW_CREDENTIAL not in repr(all_events)
        assert "synthetic-secret" not in repr(all_events)
    finally:
        reopened.close()
