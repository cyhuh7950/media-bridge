"""Opt-in accounting/v1 quote, durable claim and signed terminal receipt."""

from __future__ import annotations

import asyncio
import base64
import hashlib
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from media_bridge.accounting_v1 import (
    AccountingBinding,
    AccountingQuote,
    AccountingReceipt,
    AccountingTicket,
    SignedAccountingEnvelope,
    accounting_digest,
    sign_accounting,
    verify_accounting,
)
from media_bridge.contracts_v2 import InteropV2Request, InteropV2Result, provider_call_allowed
from media_bridge_control.db import Database
from media_bridge_control.models import (
    BridgeAccountedRequest,
    BridgeAccountingCorrection,
    BridgeBudgetAllocation,
    BridgeConversionRequest,
    BridgeProviderAttempt,
    BridgeTenantBudget,
    BridgeUsageEvent,
)
from media_bridge_gateway.provider_accounting import (
    ProviderRequestContext,
    current_provider_request,
    current_rates,
    exceeds_limit,
    price_stage,
)


def _now_ms() -> int:
    return int(datetime.now(UTC).timestamp() * 1000)


def request_binding(request: InteropV2Request) -> AccountingBinding:
    if request.mode != "eoul" or not request.assets:
        raise ValueError("accounted conversion requires Eoul images")
    digests: list[str] = []
    asset_bytes = 0
    for asset in request.assets:
        if not asset.inline_base64 or not asset.digest or asset.media_type_hint != "image":
            raise ValueError("accounted image requires a verified inline digest")
        data = base64.b64decode(asset.inline_base64, validate=True)
        digest = hashlib.sha256(data).hexdigest()
        if asset.digest != "sha256:" + digest:
            raise ValueError("accounted asset digest mismatch")
        digests.append(digest)
        asset_bytes += len(data)
    several = len(digests) > 1
    return AccountingBinding(
        request_digest=hashlib.sha256(request.request_id.encode()).hexdigest(),
        trace_digest=hashlib.sha256(request.trace_id.encode()).hexdigest(),
        idempotency_digest=hashlib.sha256(request.idempotency_key.encode()).hexdigest(),
        asset_digest=accounting_digest(digests) if several else digests[0],
        asset_bytes=asset_bytes,
        asset_count=len(digests) if several else None,
        target_digest=accounting_digest(
            {
                "model_id": request.target.model_id,
                "snapshot": request.target.capability_snapshot_digest,
                "version": request.target.capability_snapshot_version,
                "capabilities": request.target.capabilities,
                "observed_at_ms": int(request.target.observed_at.timestamp() * 1000),
                "fresh_until_ms": int(request.target.fresh_until.timestamp() * 1000),
            }
        ),
        messages_digest=accounting_digest(request.canonical_messages),
        policy_digest=accounting_digest(
            {
                "transformation": request.transformation_policy.model_dump(mode="json"),
                "hop": request.hop.model_dump(mode="json"),
                "original_retention": request.original_retention,
                "host_id": request.host_id,
            }
        ),
    )


def _never_sent(stage: dict[str, Any]) -> dict[str, Any]:
    return {
        "attempt_id": uuid4().hex,
        "stage": stage["stage"],
        "provider_id": stage["provider_id"],
        "model_id": stage["model_id"],
        "price_version": stage["price_version"],
        "state": "RELEASED",
        "usage_status": "UNKNOWN",
        "usage_digest": accounting_digest({}),
        "reserved_micros": stage["reserved_micros"],
        "calculated_micros": 0,
        "retained_micros": 0,
        "provider_billed_micros": None,
    }


class AccountedV2Service:
    def __init__(
        self,
        database: Database,
        *,
        bridge_key_id: str,
        bridge_key: Ed25519PrivateKey,
        ticket_keys: dict[str, Ed25519PublicKey],
        ocr_provider: str,
        vision_provider: str | None,
        vision_model: str | None,
    ) -> None:
        self._database = database
        self._key_id = bridge_key_id
        self._key = bridge_key
        self._ticket_keys = ticket_keys
        # The event loop keeps only weak references to tasks; these may outlive their request.
        self._settling: set[asyncio.Task[SignedAccountingEnvelope]] = set()
        self._providers: tuple[tuple[str, str, str], ...] = (
            ("OCR", ocr_provider, "document-parse"),
        )
        if vision_provider and vision_model:
            self._providers += (("VISION", vision_provider, vision_model),)

    def _price_providers(self, analysis_profile: str | None) -> tuple[tuple[str, str, str], ...]:
        if analysis_profile == "document":
            return self._providers[:1]
        if analysis_profile == "generic" and len(self._providers) == 2:
            return self._providers
        raise ValueError("analysis route is unavailable")

    def quote(
        self, binding: AccountingBinding, tenant_id: str, policy_revision: int,
        analysis_profile: str | None = "generic",
    ) -> SignedAccountingEnvelope:
        now = datetime.now(UTC)
        with self._database.session() as session:
            budget = session.get(BridgeTenantBudget, tenant_id)
            if budget is not None and budget.blocked:
                raise ValueError("accounting budget unavailable")
            stages = []
            for stage, provider, model in self._price_providers(analysis_profile):
                rates = current_rates(session, provider, model, now)
                stages.append(price_stage(rates, stage, provider, model))
            stages *= binding.asset_count or 1
            cap = sum(stage["reserved_micros"] for stage in stages)
            if budget is not None and exceeds_limit(budget, cap):
                raise ValueError("accounting budget exceeded")
        stamp = _now_ms()
        quote = AccountingQuote(
            quote_id=uuid4().hex,
            tenant_id=tenant_id,
            binding=binding,
            policy_revision=policy_revision,
            price_stages=stages,
            cap_micros=cap,
            issued_at_ms=stamp,
            expires_at_ms=stamp + 60_000,
        )
        return sign_accounting(quote, self._key_id, self._key)

    def _claim(
        self,
        quote: AccountingQuote,
        ticket: AccountingTicket,
        quote_digest: str,
        ticket_digest: str,
        analysis_profile: str | None,
    ) -> tuple[UUID, bool]:
        binding_digest = accounting_digest(quote.binding.model_dump(mode="json"))
        with self._database.session() as session:
            # The first signed ticket registers an unlimited budget bound to its project.
            # A rejected claim rolls this back.
            session.execute(
                insert(BridgeTenantBudget)
                .values(
                    tenant_id=ticket.tenant_id,
                    organization_id=ticket.organization_id,
                    project_id=ticket.project_id,
                )
                .on_conflict_do_nothing(index_elements=["tenant_id"])
            )
            budget = session.get(BridgeTenantBudget, ticket.tenant_id, with_for_update=True)
            if budget is not None and budget.organization_id is None and budget.project_id is None:
                # Registered by a request without a ticket; bind it now as a new one would be.
                budget.organization_id = ticket.organization_id
                budget.project_id = ticket.project_id
            if (
                budget is None
                or budget.organization_id != ticket.organization_id
                or budget.project_id != ticket.project_id
            ):
                raise ValueError("accounting budget unavailable")
            previous = session.scalar(
                select(BridgeAccountedRequest).where(
                    BridgeAccountedRequest.tenant_id == ticket.tenant_id,
                    BridgeAccountedRequest.idempotency_digest == quote.binding.idempotency_digest,
                )
            )
            if previous is not None:
                if (
                    previous.binding_digest != binding_digest
                    or previous.ticket_digest != ticket_digest
                ):
                    raise ValueError("accounting binding conflict")
                return previous.id, False
            if budget.blocked or exceeds_limit(budget, ticket.cap_micros):
                raise ValueError("accounting budget exceeded")
            now = datetime.now(UTC)
            current_stages = []
            for stage, provider, model in self._price_providers(analysis_profile):
                rates = current_rates(session, provider, model, now)
                current_stages.append(price_stage(rates, stage, provider, model))
            current_stages *= quote.binding.asset_count or 1
            if current_stages != quote.price_stages:
                raise ValueError("quoted price or analysis route no longer valid")
            claim_id = uuid4()
            session.add(
                BridgeAccountedRequest(
                    id=claim_id,
                    tenant_id=ticket.tenant_id,
                    request_digest=quote.binding.request_digest,
                    idempotency_digest=quote.binding.idempotency_digest,
                    binding_digest=binding_digest,
                    ticket_digest=ticket_digest,
                    quote_digest=quote_digest,
                    allocation_id=ticket.allocation_id,
                    nonce_digest=hashlib.sha256(ticket.nonce.encode()).hexdigest(),
                    organization_id=ticket.organization_id,
                    project_id=ticket.project_id,
                    cap_micros=ticket.cap_micros,
                    unclaimed_micros=ticket.cap_micros,
                    price_stages=quote.price_stages,
                    quote_payload=quote.model_dump(mode="json"),
                    ticket_payload=ticket.model_dump(mode="json"),
                    expires_at=datetime.fromtimestamp(ticket.expires_at_ms / 1000, UTC),
                )
            )
            budget.held_micros += ticket.cap_micros
            return claim_id, True

    def _finalize(
        self,
        claim_id: UUID,
        quote: AccountingQuote,
        ticket: AccountingTicket,
        result: InteropV2Result | None,
    ) -> SignedAccountingEnvelope:
        with self._database.session() as session:
            budget = session.get(BridgeTenantBudget, ticket.tenant_id, with_for_update=True)
            claim = session.get(BridgeAccountedRequest, claim_id, with_for_update=True)
            if budget is None or claim is None or claim.tenant_id != ticket.tenant_id:
                raise ValueError("accounted request unavailable")
            if claim.receipt is not None:
                return SignedAccountingEnvelope.model_validate(claim.receipt)
            rows = list(
                session.execute(
                    select(BridgeProviderAttempt, BridgeBudgetAllocation)
                    .join(
                        BridgeConversionRequest,
                        BridgeConversionRequest.id == BridgeProviderAttempt.conversion_request_id,
                    )
                    .join(
                        BridgeBudgetAllocation,
                        BridgeBudgetAllocation.attempt_id == BridgeProviderAttempt.id,
                    )
                    .where(
                        BridgeConversionRequest.tenant_id == ticket.tenant_id,
                        BridgeConversionRequest.request_id == claim_id.hex,
                    )
                    .order_by(BridgeProviderAttempt.sequence)
                )
            )
            if result is None and (
                claim.expires_at > datetime.now(UTC)
                or any(attempt.state == "SEND_STARTED" for attempt, _ in rows)
            ):
                raise ValueError("accounted request still uncertain")
            attempts: list[dict[str, Any]] = []
            for attempt, allocation in rows:
                # Attempts line up with the quoted stages one by one, so a stage that was
                # skipped because the conversion stopped is listed as released at no cost.
                while len(attempts) < attempt.sequence - 1:
                    attempts.append(_never_sent(quote.price_stages[len(attempts)]))
                usage = {
                    row.metric: row.value
                    for row in session.scalars(
                        select(BridgeUsageEvent).where(BridgeUsageEvent.attempt_id == attempt.id)
                    )
                }
                attempts.append(
                    {
                        "attempt_id": attempt.id.hex,
                        "stage": attempt.stage,
                        "provider_id": attempt.provider_id,
                        "model_id": attempt.model_id,
                        "price_version": allocation.price_version,
                        "state": allocation.state,
                        "usage_status": attempt.usage_status,
                        "usage_digest": accounting_digest(usage),
                        "reserved_micros": allocation.reserved_micros,
                        "calculated_micros": allocation.calculated_micros,
                        "retained_micros": allocation.retained_micros,
                        "provider_billed_micros": allocation.provider_billed_micros,
                    }
                )
            # Unclaimed stages never dispatched. Release only those; uncertain attempts stay held.
            budget.held_micros -= claim.unclaimed_micros
            claim.unclaimed_micros = 0
            retained = sum(attempt["retained_micros"] for attempt in attempts)
            complete = (
                result is not None
                and provider_call_allowed(result)
                and [a["stage"] for a in attempts]
                == [stage["stage"] for stage in quote.price_stages]
                and all(a["state"] == "SETTLED" for a in attempts)
            )
            calculated = [a["calculated_micros"] for a in attempts]
            receipt = AccountingReceipt(
                receipt_id=claim.id.hex,
                tenant_id=claim.tenant_id,
                request_digest=quote.binding.request_digest,
                trace_digest=quote.binding.trace_digest,
                binding_digest=claim.binding_digest,
                quote_digest=claim.quote_digest,
                ticket_digest=claim.ticket_digest,
                allocation_id=ticket.allocation_id,
                policy_revision=quote.policy_revision,
                cap_micros=claim.cap_micros,
                state="PREPARED" if complete else "HOLD" if retained else "FAILED",
                prepared_digest=accounting_digest(result.model_dump(mode="json"))
                if complete and result is not None
                else None,
                calculated_micros=sum(calculated)
                if calculated and all(v is not None for v in calculated)
                else None,
                retained_micros=retained,
                attempts=attempts,
                issued_at_ms=_now_ms(),
                expires_at_ms=ticket.expires_at_ms,
            )
            signed = sign_accounting(receipt, self._key_id, self._key)
            claim.receipt = signed.model_dump(mode="json")
            return signed

    def receipt(self, idempotency_digest: str, tenant_id: str) -> dict[str, Any]:
        with self._database.session() as session:
            row = session.scalar(
                select(BridgeAccountedRequest).where(
                    BridgeAccountedRequest.tenant_id == tenant_id,
                    BridgeAccountedRequest.idempotency_digest == idempotency_digest,
                )
            )
            if row is None:
                return {"state": "NOT_FOUND", "receipt": None}
            if row.receipt is not None:
                return {"state": row.receipt["payload"]["state"], "receipt": row.receipt}
            if (
                row.expires_at > datetime.now(UTC)
                or row.quote_payload is None
                or row.ticket_payload is None
            ):
                return {"state": "HOLD", "receipt": None}
            claim_id = row.id
            quote = AccountingQuote.model_validate(row.quote_payload)
            ticket = AccountingTicket.model_validate(row.ticket_payload)
        # Expired claims with no executing attempt can be closed using durable evidence only.
        # A send with an unknown outcome remains held and is never replayed.
        try:
            signed = self._finalize(claim_id, quote, ticket, None).model_dump(mode="json")
        except ValueError:
            return {"state": "HOLD", "receipt": None}
        return {"state": signed["payload"]["state"], "receipt": signed}

    def corrections(self, idempotency_digest: str, tenant_id: str) -> dict[str, Any]:
        with self._database.session() as session:
            claim = session.scalar(
                select(BridgeAccountedRequest).where(
                    BridgeAccountedRequest.tenant_id == tenant_id,
                    BridgeAccountedRequest.idempotency_digest == idempotency_digest,
                )
            )
            if claim is None:
                return {"state": "NOT_FOUND", "corrections": []}
            rows = session.scalars(
                select(BridgeAccountingCorrection)
                .where(BridgeAccountingCorrection.claim_id == claim.id)
                .order_by(BridgeAccountingCorrection.attempt_id)
            )
            return {"state": "FOUND", "corrections": [row.envelope for row in rows]}

    async def prepare(
        self,
        request: InteropV2Request,
        signed_quote: SignedAccountingEnvelope,
        signed_ticket: SignedAccountingEnvelope,
        *,
        tenant_id: str,
        policy_revision: int,
        convert: Callable[[InteropV2Request, str], Awaitable[InteropV2Result]],
        analysis_profile: str | None = "generic",
    ) -> dict[str, Any]:
        verify_accounting(signed_quote, {self._key_id: self._key.public_key()})
        verify_accounting(signed_ticket, self._ticket_keys)
        quote = AccountingQuote.model_validate(signed_quote.payload)
        ticket = AccountingTicket.model_validate(signed_ticket.payload)
        now = _now_ms()
        binding = request_binding(request)
        quote_digest = accounting_digest(signed_quote.model_dump(mode="json"))
        ticket_digest = accounting_digest(signed_ticket.model_dump(mode="json"))
        if (
            quote.binding != binding
            or ticket.tenant_id != tenant_id
            or quote.tenant_id != tenant_id
            or ticket.quote_digest != quote_digest
            or ticket.binding_digest != accounting_digest(binding.model_dump(mode="json"))
            or ticket.cap_micros != quote.cap_micros
            or ticket.policy_revision != policy_revision
            or quote.policy_revision != policy_revision
            or not quote.issued_at_ms
            <= ticket.issued_at_ms
            <= now
            < ticket.expires_at_ms
            <= quote.expires_at_ms
        ):
            raise ValueError("accounting ticket binding or lifetime rejected")
        claim_id, created = await asyncio.to_thread(
            self._claim, quote, ticket, quote_digest, ticket_digest, analysis_profile
        )
        if not created:
            previous = await asyncio.to_thread(self.receipt, binding.idempotency_digest, tenant_id)
            return {
                "state": "RESULT_UNAVAILABLE" if previous["receipt"] is not None else "HOLD",
                "result": None,
                "receipt": previous["receipt"],
            }
        context = ProviderRequestContext(
            tenant_id=tenant_id,
            request_id=claim_id.hex,
            canonical_request_digest=binding.request_digest,
            trace_digest=binding.trace_digest,
            policy_version=policy_revision,
            mode="accounted",
            binding_digest=ticket.binding_digest,
            accounted_id=claim_id,
        )
        result: InteropV2Result | None = None

        async def convert_and_settle() -> SignedAccountingEnvelope:
            nonlocal result
            current_provider_request.set(context)
            result = await convert(request, tenant_id)
            return await asyncio.to_thread(self._finalize, claim_id, quote, ticket, result)

        # A cancelled request must still close its claim, or its reservation stays held.
        settling = asyncio.create_task(convert_and_settle())
        self._settling.add(settling)
        settling.add_done_callback(self._settling.discard)
        signed_receipt = await asyncio.shield(settling)
        return {
            "state": signed_receipt.payload["state"],
            "result": result.model_dump(mode="json")
            if result is not None and signed_receipt.payload["state"] == "PREPARED"
            else None,
            "receipt": signed_receipt.model_dump(mode="json"),
        }
