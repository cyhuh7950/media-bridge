"""One signed ticket, several images at once: quoted places, stopping and settlement."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import select

from media_bridge.accounting_v1 import (
    AccountingQuote,
    AccountingTicket,
    SignedAccountingEnvelope,
    accounting_digest,
    sign_accounting,
)
from media_bridge.contracts_v2 import InteropV2Request, MediaBridgeV2ErrorCode
from media_bridge.preparation_v2 import _stopped
from media_bridge_control.db import Database
from media_bridge_control.models import BridgeAccountedRequest, BridgeProviderAttempt
from media_bridge_gateway.accounted_v2 import AccountedV2Service, request_binding
from media_bridge_gateway.provider_accounting import ProviderAttemptWriter, ProviderRequestContext
from tests.control.integration.test_abandoned_conversions import (
    Gateway,
    Providers,
    live_gateway,
    send_and_keep_open,
    stays,
    wait_for,
)
from tests.control.integration.test_direct_media_accounting import (
    VISION_MICROS,
    add_vision_price,
    allocation_states,
    budget_of,
    database,  # noqa: F401
)
from tests.control.integration.test_unlimited_budget import PAGE_MICROS, TENANT, add_page_price
from tests.gateway.helpers import TEST_RAW_CREDENTIAL
from tests.gateway.integration.test_image_input_limits import asset, image_bytes
from tests.gateway.integration.test_mcp_v2_prepare import v2_request

IMAGES = [asset(image_bytes("PNG", f"#0000{n:02x}")) for n in range(1, 9)]


def accepted_by_eoul(receipt: dict[str, Any], quote: dict[str, Any]) -> bool:
    """The rules of verifyAccountingSettlementReceipt in eoul-gateway b1bae66e."""
    attempts, stages = receipt["attempts"], quote["price_stages"]
    if len(attempts) > len(stages) or len({a["attempt_id"] for a in attempts}) != len(attempts):
        return False
    for attempt, stage in zip(attempts, stages, strict=False):
        calculated, retained = attempt["calculated_micros"], attempt["retained_micros"]
        reserved = attempt["reserved_micros"]
        same = all(
            attempt[key] == stage[key]
            for key in ("stage", "provider_id", "model_id", "price_version", "reserved_micros")
        )
        fits = {
            "SETTLED": calculated is not None
            and calculated <= reserved
            and attempt["usage_status"] == "MEASURED"
            and retained == 0,
            "RELEASED": retained == 0 and calculated in (None, 0),
            "RESERVED": calculated is None and retained == reserved,
            "HOLD": (calculated or 0) + retained >= reserved,
            "OVER_CAP": True,
        }[attempt["state"]]
        if not same or not fits or retained > reserved:
            return False
    known = [a["calculated_micros"] for a in attempts]
    total = sum(known) if known and None not in known else None
    held = sum(a["retained_micros"] for a in attempts)
    if receipt["calculated_micros"] != total or receipt["retained_micros"] != held:
        return False
    if receipt["state"] == "PREPARED":
        return len(attempts) == len(stages) and {a["state"] for a in attempts} == {"SETTLED"}
    return (receipt["state"] == "HOLD") == (held > 0)


class Accounted:
    """Asks for quotes, signs tickets and sends conversions the way Eoul does."""

    def __init__(self, gateway: Gateway, signer: Ed25519PrivateKey) -> None:
        self.gateway, self._signer = gateway, signer

    def call(self, payload: dict[str, Any]) -> dict[str, Any]:
        response = httpx.post(
            f"http://127.0.0.1:{self.gateway.port}/mcp/v2",
            json=payload,
            headers={
                "Authorization": f"Bearer {TEST_RAW_CREDENTIAL}",
                "Accept": "application/json, text/event-stream",
            },
            timeout=30,
        )
        assert response.status_code == 200, response.text
        content: dict[str, Any] = response.json()["result"]["structuredContent"]
        return content

    def order(self) -> tuple[dict[str, Any], dict[str, Any], str]:
        request = v2_request(assets=IMAGES, policy={"max_assets": 8, "region": "GLOBAL"})
        binding = request_binding(InteropV2Request.model_validate(request))
        quote = self.call(tool("quote_accounting", {"binding": binding.model_dump(mode="json")}))[
            "quote"
        ]
        signed = sign_accounting(ticket_for(quote), "eoul", self._signer)
        arguments = {
            "request": request, "quote": quote, "ticket": signed.model_dump(mode="json"),
        }
        return (
            tool("prepare_for_model_accounted", arguments),
            quote["payload"],
            binding.idempotency_digest,
        )

    def receipt(self, idempotency_digest: str) -> dict[str, Any]:
        found = self.call(
            tool("get_accounting_receipt", {"idempotency_digest": idempotency_digest})
        )
        return found["receipt"]["payload"] if found["receipt"] else {}


def tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }


def ticket_for(quote: dict[str, Any]) -> AccountingTicket:
    payload = quote["payload"]
    return AccountingTicket(
        version="media-bridge-accounting/v1",
        kind="ticket",
        issuer="eoul",
        organization_id="org",
        project_id="project",
        tenant_id=TENANT,
        binding_digest=accounting_digest(payload["binding"]),
        quote_digest=accounting_digest(quote),
        allocation_id="allocation",
        cap_micros=payload["cap_micros"],
        policy_revision=1,
        nonce="nonce",
        issued_at_ms=payload["issued_at_ms"],
        expires_at_ms=payload["expires_at_ms"],
    )


def service_for(database: Database, signer: Ed25519PrivateKey) -> AccountedV2Service:  # noqa: F811
    return AccountedV2Service(
        database,
        bridge_key_id="bridge",
        bridge_key=Ed25519PrivateKey.generate(),
        ticket_keys={"eoul": signer.public_key()},
        ocr_provider="ocr",
        vision_provider="vision",
        vision_model="vision-model",
    )


@contextmanager
def accounted(
    database: Database,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    providers: Providers,
) -> Iterator[Accounted]:
    add_page_price(database, None)
    add_vision_price(database)
    signer = Ed25519PrivateKey.generate()
    service = service_for(database, signer)
    with live_gateway(database, tmp_path, monkeypatch, providers, accounting=service) as gateway:
        yield Accounted(gateway, signer)


def test_eight_images_run_four_at_a_time_and_settle_in_quoted_order(
    database: Database,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    providers = Providers()
    with accounted(database, tmp_path, monkeypatch, providers) as eoul:
        payload, quote, _ = eoul.order()
        with ThreadPoolExecutor(1) as pool:
            answer = pool.submit(eoul.call, payload)
            wait_for(lambda: len(providers.calls) == 4)
            assert stays(lambda: len(providers.calls) == 4)
            providers.release.set()
            prepared = answer.result(30)

    assert prepared["state"] == "PREPARED"
    receipt = prepared["receipt"]["payload"]
    assert accepted_by_eoul(receipt, quote)
    assert receipt["calculated_micros"] == 8 * (PAGE_MICROS + VISION_MICROS)
    with database.session() as session:
        digests = session.scalars(
            select(BridgeProviderAttempt.asset_digest).order_by(BridgeProviderAttempt.sequence)
        ).all()
    expected = [image["digest"].removeprefix("sha256:") for image in IMAGES for _ in range(2)]
    assert list(digests) == expected


@pytest.mark.parametrize(("stage", "sent"), [("ocr.test", 4), ("vision.test", 8)])
def test_caller_leaving_stops_unsent_calls_and_leaves_a_usable_receipt(
    database: Database,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    sent: int,
) -> None:
    providers = Providers(hold=stage)
    with accounted(database, tmp_path, monkeypatch, providers) as eoul:
        payload, quote, key = eoul.order()
        connection = send_and_keep_open(eoul.gateway.port, "/mcp/v2", payload)
        wait_for(lambda: len(providers.calls) == sent)
        connection.close()
        time.sleep(0.3)
        providers.release.set()
        wait_for(lambda: bool(eoul.receipt(key)))

        assert stays(lambda: len(providers.calls) == sent), len(providers.calls)
        assert eoul.gateway.files() == []
        receipt = eoul.receipt(key)
        replay = eoul.call(payload)
        assert len(providers.calls) == sent

    spent = 4 * PAGE_MICROS + (4 * VISION_MICROS if sent == 8 else 0)
    assert receipt["state"] == "FAILED"
    assert receipt["calculated_micros"] == spent
    assert accepted_by_eoul(receipt, quote)
    assert (replay["state"], replay["receipt"]["payload"]) == ("RESULT_UNAVAILABLE", receipt)
    assert allocation_states(database) == ["SETTLED"] * sent
    budget = budget_of(database)
    assert budget is not None
    assert (budget.spent_micros, budget.held_micros) == (spent, 0)


def test_provider_timeout_holds_only_its_own_cost(
    database: Database,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    providers = Providers(time_out_at=2)
    with accounted(database, tmp_path, monkeypatch, providers) as eoul:
        payload, quote, _ = eoul.order()
        with ThreadPoolExecutor(1) as pool:
            answer = pool.submit(eoul.call, payload)
            wait_for(lambda: len(providers.calls) == 4)
            time.sleep(0.3)
            providers.release.set()
            prepared = answer.result(30)
        assert eoul.gateway.files() == []

    assert (prepared["state"], prepared["result"]) == ("HOLD", None)
    receipt = prepared["receipt"]["payload"]
    assert accepted_by_eoul(receipt, quote)
    assert receipt["retained_micros"] == PAGE_MICROS
    assert len(providers.calls) == 4
    budget = budget_of(database)
    assert budget is not None
    assert (budget.spent_micros, budget.held_micros) == (3 * PAGE_MICROS, PAGE_MICROS)


def claimed(database: Database) -> tuple[AccountedV2Service, Any, Any, Any]:  # noqa: F811
    add_page_price(database, None)
    add_vision_price(database)
    signer = Ed25519PrivateKey.generate()
    service = service_for(database, signer)
    request = InteropV2Request.model_validate(
        v2_request(assets=IMAGES[:2], policy={"region": "GLOBAL"})
    )
    quote = service.quote(request_binding(request), TENANT, 1)
    ticket = sign_accounting(ticket_for(quote.model_dump(mode="json")), "eoul", signer)
    return service, request, quote, ticket


async def test_cancelled_request_still_gets_its_receipt(database: Database) -> None:  # noqa: F811
    service, request, quote, ticket = claimed(database)
    started, release = asyncio.Event(), asyncio.Event()

    async def convert(*_args: Any) -> Any:
        started.set()
        await release.wait()
        return _stopped(request, "FAILED", MediaBridgeV2ErrorCode.OCR_FAILED)

    running = asyncio.create_task(
        service.prepare(
            request, quote, ticket, tenant_id=TENANT, policy_revision=1, convert=convert
        )
    )
    await started.wait()
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    key = request_binding(request).idempotency_digest
    assert service.receipt(key, TENANT)["state"] == "HOLD"
    release.set()
    for _ in range(200):
        if service.receipt(key, TENANT)["receipt"]:
            break
        await asyncio.sleep(0.01)

    found = service.receipt(key, TENANT)
    assert found["state"] == "FAILED"
    budget = budget_of(database)
    assert budget is not None and budget.held_micros == 0


def test_a_quoted_stage_is_spent_once_and_only_by_its_own_image(
    database: Database,  # noqa: F811
) -> None:
    service, _request, quote, ticket = claimed(database)
    parsed_quote = SignedAccountingEnvelope.model_validate(quote).payload
    parsed_ticket = AccountingTicket.model_validate(ticket.payload)
    claim_id, _created = service._claim(
        AccountingQuote.model_validate(parsed_quote),
        parsed_ticket,
        accounting_digest(quote.model_dump(mode="json")),
        accounting_digest(ticket.model_dump(mode="json")),
        "generic",
    )
    context = ProviderRequestContext(
        tenant_id=TENANT,
        request_id=claim_id.hex,
        canonical_request_digest="0" * 64,
        trace_digest="0" * 64,
        policy_version=1,
        mode="accounted",
        binding_digest=parsed_ticket.binding_digest,
        accounted_id=claim_id,
    )
    writer = ProviderAttemptWriter(database)

    def start(stage: str, position: int | None) -> None:
        model = "document-parse" if stage == "OCR" else "vision-model"
        writer.start(context, stage, stage.lower(), model, uuid4().bytes, position=position)

    start("OCR", 1)
    for stage, position in (("OCR", 1), ("OCR", 2), ("OCR", -1), ("OCR", None)):
        with pytest.raises(ValueError, match="replay rejected"):
            start(stage, position)
    start("VISION", 1)
    with pytest.raises(ValueError, match="replay rejected"):
        start("VISION", 1)
    start("OCR", 0)
    with pytest.raises(ValueError, match="allocation mismatch"):
        start("OCR", 0)
    with database.session() as session:
        claim = session.get(BridgeAccountedRequest, claim_id)
        assert claim is not None
        stages = json.loads(json.dumps(claim.price_stages))
        assert claim.unclaimed_micros == stages[1]["reserved_micros"]
