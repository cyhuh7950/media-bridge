"""Budgets and prices without a limit or an end date are unlimited by default."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import func, select
from starlette.testclient import TestClient

from media_bridge.accounting_v1 import (
    AccountingBinding,
    AccountingTicket,
    accounting_digest,
    sign_accounting,
)
from media_bridge.backends import OpenAICompatibleVisionBackend, UpstageOcrBackend
from media_bridge.contracts_v2 import InteropV2Request
from media_bridge_control.db import Database
from media_bridge_control.models import BridgeAccountedRequest, BridgePriceRule, BridgeTenantBudget
from media_bridge_gateway.accounted_v2 import AccountedV2Service, request_binding
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.provider_accounting import (
    ProviderAttemptWriter,
    ProviderRequestContext,
    RecordedOcrBackend,
    RecordedVisionBackend,
)
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.gateway.helpers import build_test_runtime
from tests.gateway.integration.test_mcp_v2 import BASE_URL, rpc
from tests.gateway.integration.test_mcp_v2_prepare import SETTINGS, v2_request

TENANT = "client-gateway-client"
PAGE_MICROS = 10_000


def add_page_price(database: Database, valid_until: datetime | None) -> None:
    with database.session() as session:
        session.add(
            BridgePriceRule(
                provider_id="ocr",
                model_id="document-parse",
                version="qa-v1",
                metric="pages",
                rate_numerator=PAGE_MICROS,
                rate_denominator=1,
                max_quantity=1,
                valid_from=datetime.now(UTC) - timedelta(minutes=1),
                valid_until=valid_until,
            )
        )


def add_budget(database: Database, **values: Any) -> None:
    with database.session() as session:
        session.add(BridgeTenantBudget(tenant_id=TENANT, **values))


@dataclass
class Gateway:
    client: TestClient
    database: Database
    ticket_signer: Ed25519PrivateKey
    calls: list[str]

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        response = rpc(
            self.client, "/mcp/v2", "tools/call", {"name": name, "arguments": arguments}
        )
        assert response.status_code == 200
        return response.json()["result"]["structuredContent"]

    def prepare(
        self, name: str, *, project: str = "project", **changes: Any
    ) -> dict[str, Any]:
        request = v2_request(request_id=name, idempotency_key=name, **changes)
        binding = request_binding(InteropV2Request.model_validate(request))
        quoted = self.call("quote_accounting", {"binding": binding.model_dump(mode="json")})
        quote = quoted["quote"]
        assert quote is not None, quoted
        ticket = AccountingTicket(
            version="media-bridge-accounting/v1",
            kind="ticket",
            issuer="eoul",
            organization_id="org",
            project_id=project,
            tenant_id=TENANT,
            binding_digest=accounting_digest(binding.model_dump(mode="json")),
            quote_digest=accounting_digest(quote),
            allocation_id=name,
            cap_micros=quote["payload"]["cap_micros"],
            policy_revision=1,
            nonce=name,
            issued_at_ms=quote["payload"]["issued_at_ms"],
            expires_at_ms=quote["payload"]["expires_at_ms"],
        )
        signed = sign_accounting(ticket, "eoul", self.ticket_signer).model_dump(mode="json")
        return self.call(
            "prepare_for_model_accounted",
            {"request": request, "quote": quote, "ticket": signed},
        )


@pytest.fixture()
def database(migrated_postgres: str) -> Iterator[Database]:
    value = Database(migrated_postgres)
    yield value
    value.close()


@contextmanager
def open_gateway(
    database: Database, tmp_path: Path, *, ocr_text: str = "ERROR 104", vision: bool = False
) -> Iterator[Gateway]:
    calls: list[str] = []

    async def upstream(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "vision.test":
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "A blue sky"}}],
                    "usage": {"prompt_tokens": 42, "completion_tokens": 9},
                },
            )
        return httpx.Response(200, json={"text": ocr_text, "usage": {"pages": 1}})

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
    vision_backend = RecordedVisionBackend(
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
    ticket_signer = Ed25519PrivateKey.generate()
    accounting = AccountedV2Service(
        database,
        bridge_key_id="bridge",
        bridge_key=Ed25519PrivateKey.generate(),
        ticket_keys={"eoul": ticket_signer.public_key()},
        ocr_provider="ocr",
        vision_provider="vision" if vision else None,
        vision_model="vision-model" if vision else None,
    )
    runtime, _, assets = build_test_runtime(
        tmp_path,
        ocr=ocr,
        vision=vision_backend,
        scopes=["mcp:invoke", "accounting:invoke"],
        analysis_route=not vision,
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
    with TestClient(app, base_url=BASE_URL) as client:
        yield Gateway(client, database, ticket_signer, calls)
    asyncio.run(http.aclose())


@pytest.fixture()
def gateway(database: Database, tmp_path: Path) -> Iterator[Gateway]:
    with open_gateway(database, tmp_path) as value:
        yield value


def test_unregistered_tenant_is_unlimited_and_recorded(gateway: Gateway) -> None:
    add_page_price(gateway.database, datetime.now(UTC) + timedelta(minutes=10))

    assert gateway.prepare("first")["state"] == "PREPARED"
    assert gateway.prepare("second")["state"] == "PREPARED"

    with gateway.database.session() as session:
        budget = session.get(BridgeTenantBudget, TENANT)
        assert budget is not None
        assert budget.limit_micros is None
        assert (budget.organization_id, budget.project_id) == ("org", "project")
        assert (budget.spent_micros, budget.held_micros) == (2 * PAGE_MICROS, 0)


def test_first_ticket_binds_tenant_to_its_project(gateway: Gateway) -> None:
    add_page_price(gateway.database, datetime.now(UTC) + timedelta(minutes=10))
    assert gateway.prepare("first")["state"] == "PREPARED"

    rejected = gateway.prepare("second", project="other-project")

    assert rejected["state"] == "ACCOUNTING_REJECTED"
    assert gateway.calls == ["ocr.test"]


def test_budget_without_limit_accepts_any_spend(gateway: Gateway) -> None:
    add_page_price(gateway.database, datetime.now(UTC) + timedelta(minutes=10))
    add_budget(
        gateway.database, organization_id="org", project_id="project", spent_micros=10**15
    )

    assert gateway.prepare("first")["state"] == "PREPARED"


def test_price_without_end_date_is_current(gateway: Gateway) -> None:
    add_page_price(gateway.database, None)
    add_budget(
        gateway.database, organization_id="org", project_id="project", limit_micros=PAGE_MICROS
    )

    assert gateway.prepare("first")["state"] == "PREPARED"


def service(database: Database) -> AccountedV2Service:
    return AccountedV2Service(
        database,
        bridge_key_id="bridge",
        bridge_key=Ed25519PrivateKey.generate(),
        ticket_keys={},
        ocr_provider="ocr",
        vision_provider=None,
        vision_model=None,
    )


def synthetic_binding() -> AccountingBinding:
    return request_binding(InteropV2Request.model_validate(v2_request()))


@pytest.mark.parametrize(
    ("budget", "message"),
    [
        ({"limit_micros": PAGE_MICROS - 1}, "accounting budget exceeded"),
        ({"limit_micros": 0}, "accounting budget exceeded"),
        ({"blocked": True}, "accounting budget unavailable"),
    ],
)
def test_explicit_limit_and_block_still_reject(
    database: Database, budget: dict[str, Any], message: str
) -> None:
    add_page_price(database, None)
    add_budget(database, **budget)

    with pytest.raises(ValueError, match=message):
        service(database).quote(synthetic_binding(), TENANT, 1, "document")


def test_quote_alone_does_not_register_a_tenant(database: Database) -> None:
    add_page_price(database, None)

    service(database).quote(synthetic_binding(), TENANT, 1, "document")

    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(BridgeTenantBudget)) == 0
        assert session.scalar(select(func.count()).select_from(BridgeAccountedRequest)) == 0


def test_plain_conversion_uses_unlimited_budget_and_open_price(database: Database) -> None:
    add_page_price(database, None)
    add_budget(database, spent_micros=10**15)

    ProviderAttemptWriter(database).start(
        ProviderRequestContext(
            tenant_id=TENANT,
            request_id="plain",
            canonical_request_digest="0" * 64,
            trace_digest="0" * 64,
            policy_version=1,
            mode="plain",
        ),
        "OCR",
        "ocr",
        "document-parse",
        b"synthetic",
    )

    with database.session() as session:
        stored = session.get(BridgeTenantBudget, TENANT)
        assert stored is not None and stored.held_micros == PAGE_MICROS
