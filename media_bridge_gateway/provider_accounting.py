"""Bodyless, durable provider-attempt evidence for authenticated Gateway conversions."""

from __future__ import annotations

import asyncio
import contextvars
import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from media_bridge.backends import (
    BackendStatus,
    OcrBackend,
    OcrResult,
    VisionBackend,
    VisionResult,
    vision_output_limit,
)
from media_bridge.gate import current_media_position
from media_bridge.speech import SpeechBackend, SpeechResult
from media_bridge_control.db import Database
from media_bridge_control.models import (
    BridgeAccountedRequest,
    BridgeBudgetAllocation,
    BridgeConversionRequest,
    BridgeCostEntry,
    BridgePriceRule,
    BridgeProviderAttempt,
    BridgeTenantBudget,
    BridgeUsageEvent,
)


@dataclass(frozen=True, slots=True)
class ProviderRequestContext:
    tenant_id: str
    request_id: str
    canonical_request_digest: str
    trace_digest: str
    policy_version: int
    mode: str = "legacy"
    binding_digest: str | None = None
    accounted_id: UUID | None = None


current_provider_request: contextvars.ContextVar[ProviderRequestContext | None] = (
    contextvars.ContextVar("media_bridge_provider_request", default=None)
)


class QuantityLimitError(ValueError):
    """More is asked for than the price covers, so the cost could pass the reserved amount."""


_TOKENS = frozenset({"input_tokens", "output_tokens"})
_STAGE_METRICS = {"OCR": frozenset({"pages"}), "STT": frozenset({"audio_seconds"})}

# Engines do not all report the length of a recording, so the Bridge measures it itself.
_METRIC_RECORDS = {
    "pages": ("page", "PROVIDER_RECEIPT"),
    "input_tokens": ("token", "PROVIDER_RECEIPT"),
    "output_tokens": ("token", "PROVIDER_RECEIPT"),
    "audio_seconds": ("second", "BRIDGE_MEASURED"),
}


@dataclass(frozen=True, slots=True)
class AttemptReservation:
    attempt_id: UUID
    max_output_tokens: int | None = None


def _cost(quantity: int, numerator: int, denominator: int) -> int:
    return (quantity * numerator + denominator - 1) // denominator


def current_rates(
    session: Session, provider_id: str, model_id: str, now: datetime
) -> list[BridgePriceRule]:
    return list(
        session.scalars(
            select(BridgePriceRule).where(
                BridgePriceRule.provider_id == provider_id,
                BridgePriceRule.model_id == model_id,
                BridgePriceRule.valid_from <= now,
                or_(BridgePriceRule.valid_until.is_(None), BridgePriceRule.valid_until > now),
            )
        )
    )


def exceeds_limit(budget: BridgeTenantBudget, amount_micros: int) -> bool:
    return (
        budget.limit_micros is not None
        and budget.spent_micros + budget.held_micros + amount_micros > budget.limit_micros
    )


def is_priced(rates: list[BridgePriceRule], stage: str) -> bool:
    expected = _STAGE_METRICS.get(stage, _TOKENS)
    return (
        len(rates) == len(expected)
        and {rate.metric for rate in rates} == expected
        and len({rate.version for rate in rates}) == 1
    )


def price_stage(
    rates: list[BridgePriceRule], stage: str, provider_id: str, model_id: str
) -> dict[str, Any]:
    if not is_priced(rates, stage):
        raise ValueError("provider price is unavailable or ambiguous")
    return {
        "stage": stage,
        "provider_id": provider_id,
        "model_id": model_id,
        "price_version": rates[0].version,
        "reserved_micros": sum(
            _cost(rate.max_quantity, rate.rate_numerator, rate.rate_denominator) for rate in rates
        ),
        "rules": [
            {
                "metric": rate.metric,
                "max_quantity": rate.max_quantity,
                "numerator": rate.rate_numerator,
                "denominator": rate.rate_denominator,
            }
            for rate in sorted(rates, key=lambda rate: rate.metric)
        ],
    }


def _quoted_place(
    claim: BridgeAccountedRequest, stage: dict[str, Any] | None, position: int | None
) -> int:
    """The place, counted from one, that the quote gives this stage of this image."""
    stages = claim.price_stages
    binding = (claim.quote_payload or {}).get("binding") or {}
    per_image = len(stages) // (binding.get("asset_count") or 1)
    if position is not None and position >= 0 and per_image:
        first = position * per_image
        for place in range(first, min(first + per_image, len(stages))):
            if stages[place] == stage:
                return place + 1
    raise ValueError("accounted provider replay rejected")


class ProviderAttemptWriter:
    def __init__(self, database: Database) -> None:
        self._database = database

    def start(
        self,
        context: ProviderRequestContext,
        stage: str,
        provider_id: str,
        model_id: str,
        data: bytes,
        *,
        position: int | None = None,
        quantities: dict[str, int] | None = None,
    ) -> AttemptReservation:
        """Commit an attempt before invoking the backend. No DB lock spans provider I/O.

        ``position`` counts the images of the request from zero; a quoted request needs it.
        ``quantities`` is what the call is already known to use, by metric.
        """
        with self._database.session() as session:
            budget = session.get(BridgeTenantBudget, context.tenant_id, with_for_update=True)
            claim = (
                session.get(BridgeAccountedRequest, context.accounted_id, with_for_update=True)
                if context.accounted_id
                else None
            )
            if context.accounted_id is not None and (
                budget is None
                or claim is None
                or claim.tenant_id != context.tenant_id
                or claim.binding_digest != context.binding_digest
                or claim.receipt is not None
                or claim.expires_at <= datetime.now(UTC)
            ):
                raise ValueError("accounted conversion claim invalid")
            rates = current_rates(session, provider_id, model_id, datetime.now(UTC))
            priced = is_priced(rates, stage)
            if budget is None and priced:
                # A client without a budget is unlimited, but what it uses is still recorded.
                session.execute(
                    insert(BridgeTenantBudget)
                    .values(tenant_id=context.tenant_id)
                    .on_conflict_do_nothing(index_elements=["tenant_id"])
                )
                budget = session.get(BridgeTenantBudget, context.tenant_id, with_for_update=True)
            # Without a ticket or a limit, accounting only records: it never stops a request.
            enforced = claim is not None or (
                budget is not None and budget.limit_micros is not None
            )
            if budget is not None and budget.blocked:
                raise ValueError("provider conversion budget exceeded")
            if enforced and not priced:
                raise ValueError("provider price is unavailable or ambiguous")
            if enforced and any(
                (quantities or {}).get(rate.metric, 0) > rate.max_quantity for rate in rates
            ):
                raise QuantityLimitError("quantity exceeds the priced maximum")
            reserved = 0
            expected_stage = None
            if budget is not None and priced:
                reserved = sum(
                    _cost(rate.max_quantity, rate.rate_numerator, rate.rate_denominator)
                    for rate in rates
                )
                if claim is None and exceeds_limit(budget, reserved):
                    raise ValueError("provider conversion budget exceeded")
                if claim is not None:
                    expected_stage = price_stage(rates, stage, provider_id, model_id)
                    if (
                        expected_stage not in claim.price_stages
                        or claim.unclaimed_micros < reserved
                    ):
                        raise ValueError("quoted price or allocation mismatch")
            session.execute(
                insert(BridgeConversionRequest)
                .values(
                    id=uuid4(),
                    tenant_id=context.tenant_id,
                    request_id=context.request_id,
                    canonical_request_digest=context.canonical_request_digest,
                    trace_digest=context.trace_digest,
                    binding_digest=context.binding_digest,
                    policy_version=context.policy_version,
                    mode=context.mode,
                )
                .on_conflict_do_nothing(index_elements=["tenant_id", "request_id"])
            )
            row = session.scalar(
                select(BridgeConversionRequest)
                .where(
                    BridgeConversionRequest.tenant_id == context.tenant_id,
                    BridgeConversionRequest.request_id == context.request_id,
                )
                .with_for_update()
            )
            if row is None or (
                row.canonical_request_digest != context.canonical_request_digest
                or row.trace_digest != context.trace_digest
                or row.binding_digest != context.binding_digest
                or row.policy_version != context.policy_version
                or row.mode != context.mode
            ):
                raise ValueError("conversion accounting scope conflict")
            used = select(BridgeProviderAttempt.sequence).where(
                BridgeProviderAttempt.conversion_request_id == row.id
            )
            if claim is None:
                sequence = (session.scalar(select(func.max(used.subquery().c.sequence))) or 0) + 1
            else:
                # Images run side by side, so each call takes the quoted place of its own
                # image and stage, and every place is spent at most once.
                sequence = _quoted_place(claim, expected_stage, position)
                if sequence in set(session.scalars(used)):
                    raise ValueError("accounted provider replay rejected")
            attempt_id = uuid4()
            session.add(
                BridgeProviderAttempt(
                    id=attempt_id,
                    conversion_request_id=row.id,
                    sequence=sequence,
                    stage=stage,
                    provider_id=provider_id,
                    model_id=model_id,
                    asset_digest=hashlib.sha256(data).hexdigest(),
                    asset_bytes=len(data),
                    state="SEND_STARTED",
                    usage_status="UNKNOWN",
                )
            )
            output_limit = None
            if budget is not None and priced:
                if claim is None:
                    budget.held_micros += reserved
                else:
                    claim.unclaimed_micros -= reserved
                session.flush()
                snapshots = [
                    {
                        "metric": rate.metric,
                        "max_quantity": rate.max_quantity,
                        "numerator": rate.rate_numerator,
                        "denominator": rate.rate_denominator,
                    }
                    for rate in rates
                ]
                session.add(
                    BridgeBudgetAllocation(
                        attempt_id=attempt_id,
                        tenant_id=context.tenant_id,
                        price_version=rates[0].version,
                        price_rules=snapshots,
                        reserved_micros=reserved,
                        retained_micros=reserved,
                        state="RESERVED",
                    )
                )
                session.flush()
                session.add(
                    BridgeCostEntry(
                        allocation_id=attempt_id, operation="RESERVE", amount_micros=reserved
                    )
                )
                if enforced:
                    output_limit = next(
                        (rate.max_quantity for rate in rates if rate.metric == "output_tokens"),
                        None,
                    )
        return AttemptReservation(attempt_id, output_limit)

    def finish(
        self, attempt_id: UUID, result: OcrResult | VisionResult | SpeechResult
    ) -> str | None:
        """Settle an attempt; the state is returned only when it may stop the request."""
        evidence = result.evidence
        with self._database.session() as session:
            allocation = session.get(BridgeBudgetAllocation, attempt_id)
            budget = (
                session.get(BridgeTenantBudget, allocation.tenant_id, with_for_update=True)
                if allocation
                else None
            )
            row = session.get(BridgeProviderAttempt, attempt_id, with_for_update=True)
            if row is None or row.state != "SEND_STARTED":
                raise ValueError("provider attempt is no longer writable")
            conversion = session.get(BridgeConversionRequest, row.conversion_request_id)
            enforced = (conversion is not None and conversion.mode == "accounted") or (
                budget is not None and budget.limit_micros is not None
            )
            row.status_code = result.error_code or result.status.value
            row.completed_at = datetime.now(UTC)
            if evidence is None:
                # The real adapters return no evidence only if they reject before sending.
                row.state = "NOT_SENT"
                if allocation is not None and budget is not None:
                    budget.held_micros -= allocation.reserved_micros
                    allocation.retained_micros = 0
                    allocation.state = "RELEASED"
                    session.add(
                        BridgeCostEntry(
                            allocation_id=attempt_id,
                            operation="RELEASE",
                            amount_micros=allocation.reserved_micros,
                        )
                    )
                return allocation.state if allocation is not None else None
            row.http_status = evidence.http_status
            row.usage_status = evidence.usage_status
            row.provider_request_digest = evidence.request_digest
            row.provider_response_digest = evidence.response_digest
            if result.status is not BackendStatus.FAILURE:
                row.state = "CONFIRMED_SUCCESS"
            elif evidence.http_status is None or evidence.usage_status == "UNKNOWN":
                row.state = "OUTCOME_UNKNOWN"
            else:
                row.state = "CONFIRMED_FAILURE"
            for metric, value in evidence.metrics.items():
                if metric not in _METRIC_RECORDS:
                    raise ValueError("unexpected provider usage metric")
                unit, source = _METRIC_RECORDS[metric]
                session.add(
                    BridgeUsageEvent(
                        id=uuid4(),
                        attempt_id=attempt_id,
                        metric=metric,
                        unit=unit,
                        value=value,
                        source=source,
                    )
                )
            if allocation is not None and budget is not None:
                rules = allocation.price_rules
                known = [rule for rule in rules if rule["metric"] in evidence.metrics]
                calculated = sum(
                    _cost(evidence.metrics[rule["metric"]], rule["numerator"], rule["denominator"])
                    for rule in known
                )
                allocation.calculated_micros = calculated if known else None
                over_cap = calculated > allocation.reserved_micros or any(
                    evidence.metrics[rule["metric"]] > rule["max_quantity"] for rule in known
                )
                if len(known) == len(rules) and row.state != "OUTCOME_UNKNOWN":
                    allocation.state = "OVER_CAP" if over_cap else "SETTLED"
                    budget.held_micros -= allocation.reserved_micros
                    budget.spent_micros += calculated
                    allocation.retained_micros = 0
                    session.add(
                        BridgeCostEntry(
                            allocation_id=attempt_id, operation="CAPTURE", amount_micros=calculated
                        )
                    )
                    if calculated < allocation.reserved_micros:
                        session.add(
                            BridgeCostEntry(
                                allocation_id=attempt_id,
                                operation="RELEASE",
                                amount_micros=allocation.reserved_micros - calculated,
                            )
                        )
                else:
                    allocation.state = "OVER_CAP" if over_cap else "HOLD"
                    # Capture measured usage exactly once, holding the remaining allowance
                    # for usage that has not been measured. Never turn unknown usage into zero.
                    outstanding = max(
                        allocation.reserved_micros - calculated,
                        sum(
                            _cost(rule["max_quantity"], rule["numerator"], rule["denominator"])
                            for rule in rules
                            if rule["metric"] not in evidence.metrics
                        ),
                    )
                    budget.held_micros += outstanding - allocation.reserved_micros
                    budget.spent_micros += calculated
                    allocation.retained_micros = outstanding
                    if known:
                        session.add(
                            BridgeCostEntry(
                                allocation_id=attempt_id,
                                operation="CAPTURE",
                                amount_micros=calculated,
                            )
                        )
                    session.add(
                        BridgeCostEntry(
                            allocation_id=attempt_id,
                            operation="HOLD",
                            amount_micros=outstanding,
                        )
                    )
                if over_cap and enforced:
                    budget.blocked = True
            return allocation.state if allocation is not None and enforced else None


def _log_accounting_failure(
    context: ProviderRequestContext, stage: str, step: str, error: Exception
) -> None:
    """Name the kind of failure only: a database message can repeat stored values."""

    logging.getLogger(__name__).warning(
        "provider_accounting_failed request_id=%r stage=%s step=%s error=%s",
        context.request_id, stage, step, type(error).__name__,
    )


class RecordedOcrBackend:
    def __init__(
        self, backend: OcrBackend, writer: ProviderAttemptWriter, provider_id: str
    ) -> None:
        self._backend = backend
        self._writer = writer
        self._provider_id = provider_id

    async def extract(self, *, data: bytes, mime_type: str, filename: str | None) -> OcrResult:
        context = current_provider_request.get()
        if context is None:
            return OcrResult(BackendStatus.FAILURE, error_code="accounting_context_missing")
        try:
            attempt = await asyncio.to_thread(
                self._writer.start, context, "OCR", self._provider_id, "document-parse", data,
                position=current_media_position.get(),
            )
        except Exception as error:
            _log_accounting_failure(context, "OCR", "start", error)
            return OcrResult(BackendStatus.FAILURE, error_code="accounting_unavailable")
        result = await self._backend.extract(data=data, mime_type=mime_type, filename=filename)
        try:
            state = await asyncio.to_thread(self._writer.finish, attempt.attempt_id, result)
        except Exception as error:
            _log_accounting_failure(context, "OCR", "finish", error)
            return OcrResult(BackendStatus.FAILURE, error_code="accounting_unavailable")
        if state in {"HOLD", "OVER_CAP"}:
            return OcrResult(BackendStatus.FAILURE, error_code="accounting_unsettled")
        return result


class RecordedVisionBackend:
    def __init__(
        self, backend: VisionBackend, writer: ProviderAttemptWriter, provider_id: str, model_id: str
    ) -> None:
        self._backend = backend
        self._writer = writer
        self._provider_id = provider_id
        self._model_id = model_id

    async def describe(self, *, data: bytes, mime_type: str, profile: str) -> VisionResult:
        context = current_provider_request.get()
        if context is None:
            return VisionResult(BackendStatus.FAILURE, error_code="accounting_context_missing")
        try:
            attempt = await asyncio.to_thread(
                self._writer.start, context, "VISION", self._provider_id, self._model_id, data,
                position=current_media_position.get(),
            )
        except Exception as error:
            _log_accounting_failure(context, "VISION", "start", error)
            return VisionResult(BackendStatus.FAILURE, error_code="accounting_unavailable")
        limit_token = vision_output_limit.set(attempt.max_output_tokens)
        try:
            result = await self._backend.describe(data=data, mime_type=mime_type, profile=profile)
        finally:
            vision_output_limit.reset(limit_token)
        try:
            state = await asyncio.to_thread(self._writer.finish, attempt.attempt_id, result)
        except Exception as error:
            _log_accounting_failure(context, "VISION", "finish", error)
            return VisionResult(BackendStatus.FAILURE, error_code="accounting_unavailable")
        if state in {"HOLD", "OVER_CAP"}:
            return VisionResult(BackendStatus.FAILURE, error_code="accounting_unsettled")
        return result


class RecordedSpeechBackend:
    def __init__(
        self,
        backend: SpeechBackend,
        writer: ProviderAttemptWriter,
        provider_id: str,
        model_id: str | None,
    ) -> None:
        self._backend = backend
        self._writer = writer
        self._provider_id = provider_id
        # An engine a company hosts itself often has one model and no name for it.
        self._model_id = model_id or "unspecified"

    async def transcribe(
        self,
        *,
        data: bytes,
        mime_type: str,
        seconds: int | None = None,
        deadline: float | None = None,
    ) -> SpeechResult:
        context = current_provider_request.get()
        if context is None:
            return SpeechResult(BackendStatus.FAILURE, error_code="accounting_context_missing")
        if seconds is None:
            return SpeechResult(BackendStatus.FAILURE, error_code="accounting_duration_missing")
        try:
            attempt = await asyncio.to_thread(
                self._writer.start, context, "STT", self._provider_id, self._model_id, data,
                position=current_media_position.get(),
                quantities={"audio_seconds": seconds},
            )
        except QuantityLimitError:
            return SpeechResult(BackendStatus.FAILURE, error_code="audio_too_long")
        except Exception as error:
            _log_accounting_failure(context, "STT", "start", error)
            return SpeechResult(BackendStatus.FAILURE, error_code="accounting_unavailable")
        result = await self._backend.transcribe(
            data=data, mime_type=mime_type, seconds=seconds, deadline=deadline
        )
        try:
            state = await asyncio.to_thread(self._writer.finish, attempt.attempt_id, result)
        except Exception as error:
            _log_accounting_failure(context, "STT", "finish", error)
            return SpeechResult(BackendStatus.FAILURE, error_code="accounting_unavailable")
        if state in {"HOLD", "OVER_CAP"}:
            return SpeechResult(BackendStatus.FAILURE, error_code="accounting_unsettled")
        return result
