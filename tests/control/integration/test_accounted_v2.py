from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from sqlalchemy import select
from starlette.testclient import TestClient

from media_bridge.accounting_v1 import (
    AccountingTicket,
    SignedAccountingEnvelope,
    accounting_digest,
    sign_accounting,
    verify_accounting,
)
from media_bridge.backends import OpenAICompatibleVisionBackend, UpstageOcrBackend
from media_bridge.contracts_v2 import InteropV2Request
from media_bridge_control.audit import ProviderAccountingReader
from media_bridge_control.db import Database
from media_bridge_control.models import BridgeAccountedRequest, BridgePriceRule, BridgeTenantBudget
from media_bridge_gateway.accounted_v2 import AccountedV2Service, request_binding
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


@pytest.mark.parametrize("document_only", [False, True])
def test_signed_quote_claim_receipt_and_no_replay(
    migrated_postgres: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, document_only: bool
) -> None:
    cap = 10000 if document_only else 11200
    calculated = 10000 if document_only else 10060
    expected_calls = ["ocr.test"] if document_only else ["ocr.test", "vision.test"]
    profile = "document" if document_only else "generic"
    database = Database(migrated_postgres)
    now = datetime.now(UTC)
    with database.session() as session:
        session.add(
            BridgeTenantBudget(
                tenant_id="client-gateway-client",
                limit_micros=40000,
                organization_id="org",
                project_id="project",
            )
        )
        for provider, model, metric, rate, quantity_cap in (
            ("ocr", "document-parse", "pages", 10000, 1),
            ("vision", "vision-model", "input_tokens", 1, 1000),
            ("vision", "vision-model", "output_tokens", 2, 100),
        ):
            session.add(
                BridgePriceRule(
                    provider_id=provider,
                    model_id=model,
                    version="qa-v1",
                    metric=metric,
                    rate_numerator=rate,
                    rate_denominator=1,
                    max_quantity=quantity_cap,
                    valid_from=now - timedelta(minutes=1),
                    valid_until=now + timedelta(minutes=10),
                )
            )
    calls = []

    async def upstream(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "ocr.test":
            return httpx.Response(200, json={"text": "ERROR 104", "usage": {"pages": 1}})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "red terminal"}}],
                "usage": {"prompt_tokens": 42, "completion_tokens": 9},
            },
        )

    http = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
    writer = ProviderAttemptWriter(database)
    ocr = RecordedOcrBackend(
        UpstageOcrBackend(
            endpoint="https://ocr.test/ocr",
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=http,
        ),
        writer,
        "ocr",
    )
    vision = RecordedVisionBackend(
        OpenAICompatibleVisionBackend(
            endpoint="https://vision.test/chat/completions",
            model="vision-model",
            api_key_env=None,
            credential_loader=lambda: "synthetic",
            client=http,
        ),
        writer,
        "vision",
        "vision-model",
    )
    bridge_key, eoul_key = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    accounting = AccountedV2Service(
        database,
        bridge_key_id="bridge",
        bridge_key=bridge_key,
        ticket_keys={"eoul": eoul_key.public_key()},
        ocr_provider="ocr",
        vision_provider="vision",
        vision_model="vision-model",
    )
    runtime, _, assets = build_test_runtime(
        tmp_path, ocr=ocr, vision=vision, scopes=["mcp:invoke", "accounting:invoke"],
        analysis_route=document_only,
    )
    app = build_gateway_app(
        runtime=runtime,
        asset_store=assets,
        v2_settings=SETTINGS,
        accounting=accounting,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
        ),
    )
    request = v2_request()
    binding = request_binding(InteropV2Request.model_validate(request))

    def call(client: TestClient, name: str, arguments: dict) -> dict:
        response = rpc(client, "/mcp/v2", "tools/call", {"name": name, "arguments": arguments})
        assert response.status_code == 200
        return response.json()["result"]["structuredContent"]

    try:
        with TestClient(app, base_url=BASE_URL) as client:
            quote = call(client, "quote_accounting", {"binding": binding.model_dump(mode="json")})[
                "quote"
            ]
            verify_accounting(
                SignedAccountingEnvelope.model_validate(quote), {"bridge": bridge_key.public_key()}
            )
            assert quote["payload"]["cap_micros"] == cap
            assert calls == []
            ticket = AccountingTicket(
                version="media-bridge-accounting/v1",
                kind="ticket",
                issuer="eoul",
                organization_id="org",
                project_id="project",
                tenant_id="client-gateway-client",
                binding_digest=accounting_digest(binding.model_dump(mode="json")),
                quote_digest=accounting_digest(quote),
                allocation_id="allocation",
                cap_micros=cap,
                policy_revision=1,
                nonce="nonce",
                issued_at_ms=quote["payload"]["issued_at_ms"],
                expires_at_ms=quote["payload"]["expires_at_ms"],
            )
            signed = sign_accounting(ticket, "eoul", eoul_key).model_dump(mode="json")
            tampered = {**signed, "payload": {**signed["payload"], "cap_micros": 1}}
            rejected = call(
                client,
                "prepare_for_model_accounted",
                {"request": request, "quote": quote, "ticket": tampered},
            )
            assert rejected["state"] == "ACCOUNTING_REJECTED" and calls == []
            for update in (
                {"project_id": "other-project"},
                {"tenant_id": "client-other"},
                {"expires_at_ms": ticket.issued_at_ms},
                {"policy_revision": 2},
            ):
                changed_ticket = sign_accounting(ticket.model_copy(update=update), "eoul", eoul_key)
                rejected = call(
                    client,
                    "prepare_for_model_accounted",
                    {
                        "request": request,
                        "quote": quote,
                        "ticket": changed_ticket.model_dump(mode="json"),
                    },
                )
                assert rejected["state"] == "ACCOUNTING_REJECTED" and calls == []
            changed_request = {
                **request,
                "canonical_messages": [{"role": "user", "content": "changed"}],
            }
            rejected = call(
                client,
                "prepare_for_model_accounted",
                {
                    "request": changed_request,
                    "quote": quote,
                    "ticket": signed,
                },
            )
            assert rejected["state"] == "ACCOUNTING_REJECTED" and calls == []
            prepared = call(
                client,
                "prepare_for_model_accounted",
                {"request": request, "quote": quote, "ticket": signed},
            )
            assert prepared["state"] == "PREPARED" and prepared["result"]["original_media_removed"]
            receipt = prepared["receipt"]
            verify_accounting(
                SignedAccountingEnvelope.model_validate(receipt),
                {"bridge": bridge_key.public_key()},
            )
            assert receipt["payload"]["calculated_micros"] == calculated
            assert receipt["payload"]["retained_micros"] == 0
            assert calls == expected_calls
            duplicate = call(
                client,
                "prepare_for_model_accounted",
                {"request": request, "quote": quote, "ticket": signed},
            )
            assert duplicate == {"state": "RESULT_UNAVAILABLE", "result": None, "receipt": receipt}
            looked_up = call(
                client, "get_accounting_receipt", {"idempotency_digest": binding.idempotency_digest}
            )
            assert looked_up["receipt"] == receipt
            corrections = call(
                client, "get_accounting_corrections",
                {"idempotency_digest": binding.idempotency_digest},
            )
            assert corrections == {"state": "FOUND", "corrections": []}
            assert accounting.receipt(binding.idempotency_digest, "client-other") == {
                "state": "NOT_FOUND",
                "receipt": None,
            }
            assert calls == expected_calls
        with database.session() as session:
            rows = list(session.scalars(select(BridgeAccountedRequest)))
            assert len(rows) == 1 and rows[0].unclaimed_micros == 0
            budget = session.get(BridgeTenantBudget, "client-gateway-client")
            assert budget.spent_micros == calculated and budget.held_micros == 0
        view = ProviderAccountingReader(database).list()
        assert len(view) == len(expected_calls)
        assert {row["calculated_micros"] for row in view} == (
            {10000} if document_only else {10000, 60}
        )
        assert {row["provider_billed_micros"] for row in view} == {None}
        assert {row["accounting_state"] for row in view} == {"SETTLED"}
        assert "ERROR 104" not in repr(view)
        # Simulate loss of the process after the durable claim but before any upstream call.
        interrupted_request = InteropV2Request.model_validate(
            {**request, "request_id": "interrupted-request", "idempotency_key": "interrupted-key"}
        )
        interrupted_binding = request_binding(interrupted_request)
        interrupted_quote = accounting.quote(
            interrupted_binding, "client-gateway-client", 1, profile
        )
        interrupted_ticket = ticket.model_copy(
            update={
                "binding_digest": accounting_digest(interrupted_binding.model_dump(mode="json")),
                "quote_digest": accounting_digest(interrupted_quote.model_dump(mode="json")),
                "allocation_id": "interrupted-allocation",
                "nonce": "interrupted-nonce",
                "issued_at_ms": interrupted_quote.payload["issued_at_ms"],
                "expires_at_ms": interrupted_quote.payload["expires_at_ms"],
            }
        )
        interrupted_signed = sign_accounting(interrupted_ticket, "eoul", eoul_key)

        async def interrupted_convert(*_args):
            raise RuntimeError("simulated process loss before transport")

        child_source = """
import asyncio, json, os, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from media_bridge.accounting_v1 import SignedAccountingEnvelope
from media_bridge.contracts_v2 import InteropV2Request
from media_bridge_control.db import Database
from media_bridge_gateway.accounted_v2 import AccountedV2Service
data = json.load(sys.stdin)
bridge = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(data["bridge"]))
eoul = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(data["eoul"]))
db = Database(data["database"])
service = AccountedV2Service(
    db, bridge_key_id="bridge", bridge_key=bridge,
    ticket_keys={"eoul": eoul.public_key()}, ocr_provider="ocr",
    vision_provider="vision", vision_model="vision-model",
)
async def terminate(*args):
    os._exit(91)
asyncio.run(service.prepare(
    InteropV2Request.model_validate(data["request"]),
    SignedAccountingEnvelope.model_validate(data["quote"]),
    SignedAccountingEnvelope.model_validate(data["ticket"]),
    tenant_id="client-gateway-client", policy_revision=1, convert=terminate,
    analysis_profile=data["profile"],
))
"""
        process = subprocess.run(  # noqa: S603 - fixed interpreter and static synthetic child program
            [sys.executable, "-c", child_source],
            input=json.dumps(
                {
                    "database": migrated_postgres,
                    "profile": profile,
                    "bridge": bridge_key.private_bytes(
                        Encoding.Raw, PrivateFormat.Raw, NoEncryption()
                    ).hex(),
                    "eoul": eoul_key.private_bytes(
                        Encoding.Raw, PrivateFormat.Raw, NoEncryption()
                    ).hex(),
                    "request": interrupted_request.model_dump(mode="json"),
                    "quote": interrupted_quote.model_dump(mode="json"),
                    "ticket": interrupted_signed.model_dump(mode="json"),
                }
            ),
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
        )
        assert process.returncode == 91
        restarted = AccountedV2Service(
            database,
            bridge_key_id="bridge",
            bridge_key=bridge_key,
            ticket_keys={"eoul": eoul_key.public_key()},
            ocr_provider="ocr",
            vision_provider="vision",
            vision_model="vision-model",
        )
        assert (
            restarted.receipt(binding.idempotency_digest, "client-gateway-client")["receipt"]
            == receipt
        )
        assert restarted.receipt(
            interrupted_binding.idempotency_digest, "client-gateway-client"
        ) == {
            "state": "HOLD",
            "receipt": None,
        }
        held = asyncio.run(
            restarted.prepare(
                interrupted_request,
                interrupted_quote,
                interrupted_signed,
                tenant_id="client-gateway-client",
                policy_revision=1,
                convert=interrupted_convert,
            )
        )
        assert held == {"state": "HOLD", "result": None, "receipt": None}
        assert calls == expected_calls
        with database.session() as session:
            budget = session.get(BridgeTenantBudget, "client-gateway-client")
            assert budget.spent_micros == calculated and budget.held_micros == cap

        class Later(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + timedelta(minutes=2)

        monkeypatch.setattr("media_bridge_gateway.accounted_v2.datetime", Later)
        restored = restarted.receipt(
            interrupted_binding.idempotency_digest, "client-gateway-client"
        )
        assert restored["state"] == "FAILED"
        assert restored["receipt"]["payload"]["retained_micros"] == 0
        assert restored == restarted.receipt(
            interrupted_binding.idempotency_digest, "client-gateway-client"
        )
        assert calls == expected_calls
        with database.session() as session:
            budget = session.get(BridgeTenantBudget, "client-gateway-client")
            assert budget.spent_micros == calculated and budget.held_micros == 0
    finally:
        asyncio.run(http.aclose())
        database.close()
