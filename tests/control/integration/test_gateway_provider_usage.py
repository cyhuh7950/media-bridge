from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from starlette.testclient import TestClient

from media_bridge.backends import OpenAICompatibleVisionBackend, UpstageOcrBackend
from media_bridge_control.db import Database
from media_bridge_control.models import (
    BridgeBudgetAllocation,
    BridgeConversionRequest,
    BridgeCostEntry,
    BridgePriceRule,
    BridgeProviderAttempt,
    BridgeTenantBudget,
    BridgeUsageEvent,
)
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.provider_accounting import (
    ProviderAttemptWriter,
    RecordedOcrBackend,
    RecordedVisionBackend,
)
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.gateway.helpers import build_test_runtime
from tests.gateway.integration.test_mcp_v2 import BASE_URL, rpc
from tests.gateway.integration.test_mcp_v2_prepare import SETTINGS, v2_request


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "vision_timeout",
        "missing_usage",
        "ocr_timeout",
        "priced_success",
        "priced_vision_timeout",
        "priced_deny",
        "priced_missing_usage",
        "priced_partial_usage",
        "priced_over_cap",
    ],
)
def test_provider_usage_persists_without_original_body(
    migrated_postgres: str, tmp_path: Path, scenario: str
) -> None:
    database = Database(migrated_postgres)
    calls: list[str] = []
    marker = "UNSTORED_PROVIDER_BODY"
    priced = scenario.startswith("priced_")
    case = scenario.removeprefix("priced_")
    if priced:
        now = datetime.now(UTC)
        with database.session() as session:
            session.add(
                BridgeTenantBudget(
                    tenant_id="client-gateway-client",
                    limit_micros=1 if case == "deny" else 20000,
                )
            )
            for provider, model, metric, rate, maximum in (
                ("ocr-provider", "document-parse", "pages", 10000, 1),
                ("vision-provider", "vision-model", "input_tokens", 1, 1000),
                ("vision-provider", "vision-model", "output_tokens", 2, 100),
            ):
                session.add(
                    BridgePriceRule(
                        provider_id=provider,
                        model_id=model,
                        metric=metric,
                        version="synthetic-v1",
                        rate_numerator=rate,
                        rate_denominator=1,
                        max_quantity=maximum,
                        valid_from=now - timedelta(minutes=1),
                        valid_until=now + timedelta(minutes=10),
                    )
                )

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "ocr.test":
            calls.append("OCR")
            if case == "ocr_timeout":
                raise httpx.ReadTimeout("private upstream details", request=request)
            return httpx.Response(
                200,
                json={"text": "ERROR 104", "usage": {"pages": 1}},
                headers={"x-request-id": marker},
            )
        calls.append("VISION")
        if priced:
            assert json.loads(request.content)["max_completion_tokens"] == 100
        if case == "vision_timeout":
            raise httpx.ReadTimeout("private upstream details", request=request)
        payload = {"choices": [{"message": {"content": "red terminal"}}]}
        if case != "missing_usage":
            payload["usage"] = {
                "prompt_tokens": 1001 if case == "over_cap" else 42,
                "completion_tokens": 9,
            }
            if case == "partial_usage":
                del payload["usage"]["completion_tokens"]
        return httpx.Response(200, json=payload)

    upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    writer = ProviderAttemptWriter(database)
    ocr = RecordedOcrBackend(
        UpstageOcrBackend(
            endpoint="https://ocr.test/v1/document-digitization",
            api_key_env=None,
            credential_loader=lambda: "synthetic-key",
            client=upstream,
        ),
        writer,
        "ocr-provider",
    )
    vision = RecordedVisionBackend(
        OpenAICompatibleVisionBackend(
            endpoint="https://vision.test/v1/chat/completions",
            model="vision-model",
            api_key_env=None,
            credential_loader=lambda: "synthetic-key",
            client=upstream,
        ),
        writer,
        "vision-provider",
        "vision-model",
    )
    runtime, downstream, assets = build_test_runtime(tmp_path, ocr=ocr, vision=vision)
    app = build_gateway_app(
        runtime=runtime,
        asset_store=assets,
        v2_settings=SETTINGS,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
        ),
    )
    request = v2_request()
    try:
        with TestClient(app, base_url=BASE_URL) as client:
            response = rpc(
                client, "/mcp/v2", "tools/call", {"name": "prepare_for_model", "arguments": request}
            )
            assert response.status_code == 200
            status = response.json()["result"]["structuredContent"]["status"]
            if case == "success" or (case == "missing_usage" and not priced):
                assert status == "PREPARED"
                # V2's existing successful short-term replay returns the same result.
                second = rpc(
                    client,
                    "/mcp/v2",
                    "tools/call",
                    {"name": "prepare_for_model", "arguments": request},
                )
                assert second.json()["result"]["structuredContent"]["status"] == "PREPARED"
            else:
                assert status == "FAILED"
        assert calls == (
            [] if case == "deny" else ["OCR"] if case == "ocr_timeout" else ["OCR", "VISION"]
        )
        assert downstream.requests == []
    finally:
        asyncio.run(upstream.aclose())
        database.close()

    reopened = Database(migrated_postgres)
    try:
        with reopened.session() as session:
            requests = list(session.scalars(select(BridgeConversionRequest)))
            if case == "deny":
                assert requests == []
                assert list(session.scalars(select(BridgeProviderAttempt))) == []
                return
            assert len(requests) == 1
            assert requests[0].tenant_id == "client-gateway-client"
            assert requests[0].canonical_request_digest == hashlib.sha256(b"request-1").hexdigest()
            attempts = list(
                session.scalars(
                    select(BridgeProviderAttempt).order_by(BridgeProviderAttempt.sequence)
                )
            )
            assert [attempt.stage for attempt in attempts] == calls
            if case == "ocr_timeout":
                assert attempts[0].state == "OUTCOME_UNKNOWN"
            else:
                assert (
                    attempts[0].provider_request_digest
                    == hashlib.sha256(marker.encode()).hexdigest()
                )
                assert attempts[0].state == "CONFIRMED_SUCCESS"
                assert attempts[0].usage_status == "MEASURED"
                assert attempts[1].usage_status == (
                    "MEASURED"
                    if case in {"success", "over_cap"}
                    else "PARTIAL"
                    if case == "partial_usage"
                    else "UNKNOWN"
                )
                assert attempts[1].state == (
                    "OUTCOME_UNKNOWN" if case == "vision_timeout" else "CONFIRMED_SUCCESS"
                )
            usage = {
                event.metric: event.value for event in session.scalars(select(BridgeUsageEvent))
            }
            assert usage == (
                {"pages": 1, "input_tokens": 1001 if case == "over_cap" else 42, "output_tokens": 9}
                if case in {"success", "over_cap"}
                else {"pages": 1, "input_tokens": 42}
                if case == "partial_usage"
                else {}
                if case == "ocr_timeout"
                else {"pages": 1}
            )
            if priced:
                budget = session.get(BridgeTenantBudget, "client-gateway-client")
                allocations = [
                    session.get(BridgeBudgetAllocation, attempt.id) for attempt in attempts
                ]
                assert allocations[0].state == "SETTLED"
                assert allocations[0].calculated_micros == 10000
                assert allocations[0].provider_billed_micros is None
                if case == "success":
                    assert allocations[1].state == "SETTLED"
                    assert allocations[1].calculated_micros == 60
                    assert budget.spent_micros == 10060 and budget.held_micros == 0
                elif case == "over_cap":
                    assert allocations[1].state == "OVER_CAP" and budget.blocked
                    assert budget.spent_micros == 11019 and budget.held_micros == 0
                elif case == "partial_usage":
                    assert allocations[1].state == "HOLD"
                    assert allocations[1].calculated_micros == 42
                    assert allocations[1].retained_micros == 1158
                    assert budget.spent_micros == 10042 and budget.held_micros == 1158
                else:
                    assert allocations[1].state == "HOLD"
                    assert allocations[1].calculated_micros is None
                    assert budget.spent_micros == 10000 and budget.held_micros == 1200
                entries = list(session.scalars(select(BridgeCostEntry)))
                assert len([entry for entry in entries if entry.operation == "RESERVE"]) == 2
    finally:
        reopened.close()
