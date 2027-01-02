"""What a speech engine heard is recorded and charged by the second."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from media_bridge.backends import BackendStatus, ProviderEvidence
from media_bridge.speech import SpeechResult
from media_bridge_control.db import Database
from media_bridge_control.models import (
    BridgeBudgetAllocation,
    BridgePriceRule,
    BridgeProviderAttempt,
    BridgeTenantBudget,
    BridgeUsageEvent,
)
from media_bridge_gateway.provider_accounting import (
    ProviderAttemptWriter,
    ProviderRequestContext,
    QuantityLimitError,
    RecordedSpeechBackend,
    current_provider_request,
)

TENANT = "client-gateway-client"
RATE = 100
LONGEST = 60
CONTEXT = ProviderRequestContext(
    tenant_id=TENANT,
    request_id="speech",
    canonical_request_digest="0" * 64,
    trace_digest="0" * 64,
    policy_version=1,
    mode="plain",
)


def evidence(http_status: int | None, **metrics: int) -> ProviderEvidence:
    return ProviderEvidence(http_status, None, None, metrics, ("audio_seconds",))


DONE = SpeechResult(BackendStatus.SUCCESS, "hello", evidence=evidence(200, audio_seconds=11))
SILENT = SpeechResult(BackendStatus.NO_TEXT, evidence=evidence(200, audio_seconds=11))
REFUSED = SpeechResult(
    BackendStatus.FAILURE, error_code="upstream_http", evidence=evidence(400, audio_seconds=0)
)
UNKNOWN = SpeechResult(BackendStatus.FAILURE, error_code="timeout", evidence=evidence(None))
NOT_SENT = SpeechResult(BackendStatus.FAILURE, error_code="configuration")


class Engine:
    def __init__(self, result: SpeechResult) -> None:
        self.result = result
        self.calls: list[tuple[bytes, str, int | None, float | None]] = []

    async def transcribe(
        self,
        *,
        data: bytes,
        mime_type: str,
        seconds: int | None = None,
        deadline: float | None = None,
    ) -> SpeechResult:
        self.calls.append((data, mime_type, seconds, deadline))
        return self.result


@pytest.fixture()
def database(migrated_postgres: str) -> Iterator[Database]:
    value = Database(migrated_postgres)
    yield value
    value.close()


@pytest.fixture(autouse=True)
def request_context() -> Iterator[None]:
    token = current_provider_request.set(CONTEXT)
    yield
    current_provider_request.reset(token)


def add_price(
    database: Database, *, rate: int = RATE, model: str = "whisper", metric: str = "audio_seconds"
) -> None:
    with database.session() as session:
        session.add(
            BridgePriceRule(
                provider_id="stt",
                model_id=model,
                version="v1",
                metric=metric,
                rate_numerator=rate,
                rate_denominator=1,
                max_quantity=LONGEST,
                valid_from=datetime.now(UTC) - timedelta(minutes=1),
            )
        )


def add_limit(database: Database, limit: int) -> None:
    with database.session() as session:
        session.add(BridgeTenantBudget(tenant_id=TENANT, limit_micros=limit))


async def hear(
    database: Database, engine: Engine, *, seconds: int | None = 11, model: str | None = "whisper"
) -> SpeechResult:
    recorded = RecordedSpeechBackend(engine, ProviderAttemptWriter(database), "stt", model)
    return await recorded.transcribe(
        data=b"sound", mime_type="audio/flac", seconds=seconds, deadline=12.5
    )


@pytest.mark.parametrize("limit", [None, 100_000])
@pytest.mark.parametrize(
    ("result", "state", "money", "spent", "held", "usage"),
    [
        (DONE, "CONFIRMED_SUCCESS", "SETTLED", 11 * RATE, 0, 11),
        (SILENT, "CONFIRMED_SUCCESS", "SETTLED", 11 * RATE, 0, 11),
        (REFUSED, "CONFIRMED_FAILURE", "SETTLED", 0, 0, 0),
        (UNKNOWN, "OUTCOME_UNKNOWN", "HOLD", 0, LONGEST * RATE, None),
        (NOT_SENT, "NOT_SENT", "RELEASED", 0, 0, None),
    ],
)
async def test_each_outcome_settles(
    database: Database,
    limit: int | None,
    result: SpeechResult,
    state: str,
    money: str,
    spent: int,
    held: int,
    usage: int | None,
) -> None:
    add_price(database)
    if limit is not None:
        add_limit(database, limit)
    engine = Engine(result)

    heard = await hear(database, engine)

    if limit is not None and money == "HOLD":
        assert heard == SpeechResult(BackendStatus.FAILURE, error_code="accounting_unsettled")
    else:
        assert heard is result
    assert engine.calls == [(b"sound", "audio/flac", 11, 12.5)]
    with database.session() as session:
        attempt = session.scalars(select(BridgeProviderAttempt)).one()
        assert (attempt.stage, attempt.provider_id, attempt.model_id) == ("STT", "stt", "whisper")
        assert attempt.state == state
        allocation = session.get(BridgeBudgetAllocation, attempt.id)
        assert allocation is not None and allocation.state == money
        budget = session.get(BridgeTenantBudget, TENANT)
        assert budget is not None
        assert (budget.spent_micros, budget.held_micros) == (spent, held)
        events = [
            (event.metric, event.unit, event.value, event.source)
            for event in session.scalars(select(BridgeUsageEvent))
        ]
        assert events == (
            [] if usage is None else [("audio_seconds", "second", usage, "BRIDGE_MEASURED")]
        )


async def test_free_engine_is_settled_at_zero(database: Database) -> None:
    add_price(database, rate=0)
    add_limit(database, 0)

    assert await hear(database, Engine(DONE)) is DONE

    with database.session() as session:
        allocation = session.scalars(select(BridgeBudgetAllocation)).one()
        assert (allocation.state, allocation.calculated_micros) == ("SETTLED", 0)


async def test_unpriced_engine_is_recorded_without_a_limit(database: Database) -> None:
    assert await hear(database, Engine(DONE), model=None) is DONE

    with database.session() as session:
        attempt = session.scalars(select(BridgeProviderAttempt)).one()
        assert attempt.model_id == "unspecified"
        assert session.scalars(select(BridgeUsageEvent)).one().value == 11
        assert session.scalars(select(BridgeBudgetAllocation)).all() == []


@pytest.mark.parametrize("metric", [None, "pages"])
async def test_limited_tenant_needs_a_price_by_the_second(
    database: Database, metric: str | None
) -> None:
    add_limit(database, 100_000)
    if metric is not None:
        add_price(database, metric=metric)
    engine = Engine(DONE)

    result = await hear(database, engine)

    assert result.error_code == "accounting_unavailable"
    assert engine.calls == []


async def test_audio_above_the_priced_length_is_refused_before_anything_is_reserved(
    database: Database,
) -> None:
    add_price(database)
    add_limit(database, 100_000)
    engine = Engine(DONE)

    result = await hear(database, engine, seconds=LONGEST + 1)

    assert result == SpeechResult(BackendStatus.FAILURE, error_code="audio_too_long")
    assert engine.calls == []
    with database.session() as session:
        assert session.scalars(select(BridgeProviderAttempt)).all() == []
        budget = session.get(BridgeTenantBudget, TENANT)
        assert budget is not None and budget.held_micros == 0
    assert (await hear(database, engine, seconds=LONGEST)) is DONE


async def test_audio_length_is_not_limited_without_a_budget_limit(database: Database) -> None:
    add_price(database)
    longer = SpeechResult(
        BackendStatus.SUCCESS, "hello", evidence=evidence(200, audio_seconds=LONGEST + 1)
    )

    assert await hear(database, Engine(longer), seconds=LONGEST + 1) is longer


def test_quantity_limit_is_its_own_error(database: Database) -> None:
    add_price(database)
    add_limit(database, 100_000)

    assert issubclass(QuantityLimitError, ValueError)
    with pytest.raises(QuantityLimitError):
        ProviderAttemptWriter(database).start(
            CONTEXT, "STT", "stt", "whisper", b"sound", quantities={"audio_seconds": LONGEST + 1}
        )


async def test_unmeasured_audio_is_not_sent(database: Database) -> None:
    engine = Engine(DONE)

    result = await hear(database, engine, seconds=None)

    assert result == SpeechResult(BackendStatus.FAILURE, error_code="accounting_duration_missing")
    assert engine.calls == []
    with database.session() as session:
        assert session.scalars(select(BridgeProviderAttempt)).all() == []


async def test_call_outside_a_request_is_not_sent(database: Database) -> None:
    current_provider_request.set(None)
    engine = Engine(DONE)

    result = await hear(database, engine)

    assert result.error_code == "accounting_context_missing"
    assert engine.calls == []
