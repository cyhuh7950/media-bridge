"""Images sent straight to /v1 are charged to the client, and recording never breaks them."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from starlette.testclient import TestClient

from media_bridge.backends import AnthropicVisionBackend, UpstageOcrBackend
from media_bridge_control.db import Database
from media_bridge_control.models import (
    BridgeBudgetAllocation,
    BridgePriceRule,
    BridgeProviderAttempt,
    BridgeTenantBudget,
)
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.provider_accounting import (
    ProviderAttemptWriter,
    RecordedOcrBackend,
    RecordedVisionBackend,
)
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.control.integration.test_unlimited_budget import (
    PAGE_MICROS,
    TENANT,
    add_budget,
    add_page_price,
    open_gateway,
)
from tests.gateway.helpers import build_test_runtime
from tests.gateway.integration.test_direct_media_policy import GLOBAL, ROUTES, declared, send
from tests.gateway.integration.test_history_images import conversation, post

VISION_MICROS = 42 * 1 + 9 * 2
MEASURED = {"input_tokens": 42, "output_tokens": 9}


def add_vision_price(database: Database, *, input_limit: int = 1000) -> None:
    with database.session() as session:
        for metric, rate, maximum in (("input_tokens", 1, input_limit), ("output_tokens", 2, 100)):
            session.add(
                BridgePriceRule(
                    provider_id="vision",
                    model_id="vision-model",
                    version="qa-v1",
                    metric=metric,
                    rate_numerator=rate,
                    rate_denominator=1,
                    max_quantity=maximum,
                    valid_from=datetime.now(UTC) - timedelta(minutes=1),
                )
            )


@pytest.fixture()
def database(migrated_postgres: str) -> Iterator[Database]:
    value = Database(migrated_postgres)
    yield value
    value.close()


@contextmanager
def direct_gateway(
    database: Database, tmp_path: Path, *, usage: dict[str, int] | None = MEASURED
) -> Iterator[tuple[TestClient, list[str]]]:
    calls: list[str] = []

    async def provider(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "vision.test":
            body: dict[str, Any] = {"content": [{"type": "text", "text": "A blue sky"}]}
            if usage is not None:
                body["usage"] = usage
            return httpx.Response(200, json=body)
        return httpx.Response(200, json={"text": "ERROR 104", "usage": {"pages": 1}})

    http = httpx.AsyncClient(transport=httpx.MockTransport(provider))
    writer = ProviderAttemptWriter(database)
    runtime, downstream, assets = build_test_runtime(
        tmp_path,
        ocr=RecordedOcrBackend(
            UpstageOcrBackend(
                endpoint="https://ocr.test/v1",
                api_key_env=None,
                credential_loader=lambda: "synthetic",
                client=http,
            ),
            writer,
            "ocr",
        ),
        vision=RecordedVisionBackend(
            AnthropicVisionBackend(
                endpoint="https://vision.test/v1",
                model="vision-model",
                api_key_env=None,
                credential_loader=lambda: "synthetic",
                client=http,
            ),
            writer,
            "vision",
            "vision-model",
        ),
    )
    downstream.stream_release.set()
    app = build_gateway_app(
        runtime=runtime,
        asset_store=assets,
        v2_settings=GLOBAL,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
        ),
    )
    with TestClient(app) as client:
        yield client, calls
    asyncio.run(http.aclose())


def budget_of(database: Database) -> BridgeTenantBudget | None:
    with database.session() as session:
        row = session.get(BridgeTenantBudget, TENANT)
        if row is not None:
            session.expunge(row)
        return row


def allocation_states(database: Database) -> list[str | None]:
    with database.session() as session:
        rows = session.execute(
            select(BridgeProviderAttempt.stage, BridgeBudgetAllocation.state)
            .outerjoin(
                BridgeBudgetAllocation,
                BridgeBudgetAllocation.attempt_id == BridgeProviderAttempt.id,
            )
            .order_by(BridgeProviderAttempt.sequence)
        ).all()
        return [state for _, state in rows]


@ROUTES
@pytest.mark.parametrize("stream", [False, True])
def test_direct_image_is_charged_to_an_unregistered_client(
    database: Database, tmp_path: Path, route: str, stream: bool
) -> None:
    add_page_price(database, None)
    add_vision_price(database)

    with direct_gateway(database, tmp_path) as (client, calls):
        response = send(client, route, declared("GLOBAL"), stream=stream)

    assert response.status_code == 200, response.text
    assert calls == ["ocr.test", "vision.test"]
    budget = budget_of(database)
    assert budget is not None and budget.limit_micros is None
    assert (budget.spent_micros, budget.held_micros) == (PAGE_MICROS + VISION_MICROS, 0)
    assert allocation_states(database) == ["SETTLED", "SETTLED"]


def test_denied_image_and_plain_text_register_nothing(database: Database, tmp_path: Path) -> None:
    add_page_price(database, None)
    add_vision_price(database)

    with direct_gateway(database, tmp_path) as (client, calls):
        denied = send(client, "/v1/chat/completions", declared("KR"))
        text = send(client, "/v1/chat/completions", [], image=False)

    assert (denied.status_code, text.status_code) == (403, 200)
    assert calls == []
    assert budget_of(database) is None


@pytest.mark.parametrize("priced_ocr", [False, True])
def test_missing_price_does_not_break_an_unlimited_client(
    database: Database, tmp_path: Path, priced_ocr: bool
) -> None:
    if priced_ocr:
        add_page_price(database, None)

    with direct_gateway(database, tmp_path) as (client, calls):
        response = send(client, "/v1/chat/completions", declared("GLOBAL"))

    assert response.status_code == 200, response.text
    assert calls == ["ocr.test", "vision.test"]
    assert allocation_states(database) == ["SETTLED" if priced_ocr else None, None]
    budget = budget_of(database)
    assert (budget.spent_micros if budget else 0) == (PAGE_MICROS if priced_ocr else 0)


def test_usage_above_the_quoted_size_is_charged_without_blocking(
    database: Database, tmp_path: Path
) -> None:
    add_page_price(database, None)
    add_vision_price(database, input_limit=10)

    with direct_gateway(database, tmp_path) as (client, _):
        first = send(client, "/v1/chat/completions", declared("GLOBAL"))
        second = send(client, "/v1/chat/completions", declared("GLOBAL"))

    assert (first.status_code, second.status_code) == (200, 200)
    budget = budget_of(database)
    assert budget is not None and not budget.blocked
    assert (budget.spent_micros, budget.held_micros) == (2 * (PAGE_MICROS + VISION_MICROS), 0)


def test_unmeasured_usage_is_held_but_still_answers(database: Database, tmp_path: Path) -> None:
    add_page_price(database, None)
    add_vision_price(database)

    with direct_gateway(database, tmp_path, usage=None) as (client, _):
        response = send(client, "/v1/chat/completions", declared("GLOBAL"))

    assert response.status_code == 200, response.text
    budget = budget_of(database)
    assert budget is not None
    assert (budget.spent_micros, budget.held_micros) == (PAGE_MICROS, 1200)


@pytest.mark.parametrize("values", [{"limit_micros": PAGE_MICROS - 1}, {"blocked": True}])
def test_explicit_limit_or_block_stops_before_any_provider(
    database: Database, tmp_path: Path, values: dict[str, Any]
) -> None:
    add_page_price(database, None)
    add_vision_price(database)
    add_budget(database, **values)

    with direct_gateway(database, tmp_path) as (client, calls):
        response = send(client, "/v1/chat/completions", declared("GLOBAL"))

    assert response.status_code != 200
    assert calls == []


def test_explicit_limit_still_requires_a_price(database: Database, tmp_path: Path) -> None:
    add_budget(database, limit_micros=10**9)

    with direct_gateway(database, tmp_path) as (client, calls):
        response = send(client, "/v1/chat/completions", declared("GLOBAL"))

    assert response.status_code != 200
    assert calls == []


def test_client_first_seen_on_the_direct_path_can_still_use_tickets(
    database: Database, tmp_path: Path
) -> None:
    add_page_price(database, None)
    add_budget(database, spent_micros=5)

    with open_gateway(database, tmp_path) as gateway:
        assert gateway.prepare("first")["state"] == "PREPARED"
        assert gateway.prepare("second", project="other")["state"] == "ACCOUNTING_REJECTED"

    budget = budget_of(database)
    assert budget is not None
    assert (budget.organization_id, budget.project_id) == ("org", "project")
    assert budget.spent_micros == 5 + PAGE_MICROS


def test_images_converted_at_once_are_each_settled(database: Database, tmp_path: Path) -> None:
    add_page_price(database, None)
    add_vision_price(database)
    body = conversation("/v1/chat/completions", [("user", "One", 6), ("user", "Two", 6)])

    with direct_gateway(database, tmp_path) as (client, calls):
        response = post(client, "/v1/chat/completions", body, declared("GLOBAL"))

    assert response.status_code == 200, response.text
    assert (calls.count("ocr.test"), calls.count("vision.test")) == (12, 12)
    assert allocation_states(database) == ["SETTLED"] * 24
    budget = budget_of(database)
    assert budget is not None
    assert (budget.spent_micros, budget.held_micros) == (12 * (PAGE_MICROS + VISION_MICROS), 0)
    with database.session() as session:
        sequences = session.scalars(select(BridgeProviderAttempt.sequence)).all()
    assert sorted(sequences) == list(range(1, 25))
