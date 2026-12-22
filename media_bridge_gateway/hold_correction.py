"""Operator-only, additive signed zero-charge correction for an original Vision HOLD."""

from __future__ import annotations

import argparse
import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import select

from media_bridge.accounting_v1 import (
    AccountingCorrection,
    AccountingReceipt,
    SignedAccountingEnvelope,
    accounting_digest,
    sign_accounting,
    verify_accounting,
)
from media_bridge_control.db import Database
from media_bridge_control.models import (
    BridgeAccountedRequest,
    BridgeAccountingCorrection,
    BridgeBudgetAllocation,
    BridgeConversionRequest,
    BridgeCostEntry,
    BridgeProviderAttempt,
    BridgeTenantBudget,
    BridgeUsageEvent,
)


def release_vision_hold(
    database: Database,
    *,
    claim_id: UUID,
    attempt_id: UUID,
    expected_micros: int,
    key_id: str,
    key: Ed25519PrivateKey,
) -> SignedAccountingEnvelope:
    """Require a signed HOLD, no captures, and explicit zero-charge evidence."""
    if expected_micros <= 0:
        raise ValueError("positive expected HOLD required")
    keys = {key_id: key.public_key()}
    with database.session() as session:
        tenant = session.scalar(
            select(BridgeAccountedRequest.tenant_id).where(BridgeAccountedRequest.id == claim_id)
        )
        if tenant is None:
            raise ValueError("claim not found")
        budget = session.get(BridgeTenantBudget, tenant, with_for_update=True)
        claim = session.get(BridgeAccountedRequest, claim_id, with_for_update=True)
        if budget is None or claim is None or claim.tenant_id != tenant or claim.receipt is None:
            raise ValueError("signed claim required")
        original = SignedAccountingEnvelope.model_validate(claim.receipt)
        verify_accounting(original, keys)
        receipt = AccountingReceipt.model_validate(original.payload)
        if (
            receipt.state != "HOLD"
            or receipt.receipt_id != claim_id.hex
            or receipt.tenant_id != tenant
            or receipt.request_digest != claim.request_digest
            or receipt.binding_digest != claim.binding_digest
            or receipt.quote_digest != claim.quote_digest
            or receipt.ticket_digest != claim.ticket_digest
            or receipt.allocation_id != claim.allocation_id
            or claim.unclaimed_micros != 0
        ):
            raise ValueError("original HOLD binding mismatch")
        matches = [item for item in receipt.attempts if item.get("attempt_id") == attempt_id.hex]
        if len(matches) != 1:
            raise ValueError("attempt is not bound to original receipt")
        evidence = matches[0]
        if (
            evidence.get("stage") != "VISION"
            or evidence.get("state") != "HOLD"
            or evidence.get("usage_status") != "UNKNOWN"
            or evidence.get("retained_micros") != expected_micros
            or evidence.get("calculated_micros") is not None
            or evidence.get("provider_billed_micros") is not None
        ):
            raise ValueError("original attempt does not match approved HOLD")
        saved = session.get(BridgeAccountingCorrection, attempt_id)
        if saved is not None:
            result = SignedAccountingEnvelope.model_validate(saved.envelope)
            verify_accounting(result, keys)
            correction = AccountingCorrection.model_validate(result.payload)
            if (
                saved.claim_id != claim_id
                or correction.receipt_digest != accounting_digest(claim.receipt)
                or correction.receipt_id != claim.id.hex
                or correction.tenant_id != tenant
                or correction.request_digest != claim.request_digest
                or correction.allocation_id != claim.allocation_id
                or correction.attempt_id != attempt_id.hex
                or correction.released_micros != expected_micros
            ):
                raise ValueError("existing correction conflicts")
            return result
        attempt = session.get(BridgeProviderAttempt, attempt_id, with_for_update=True)
        allocation = session.get(BridgeBudgetAllocation, attempt_id, with_for_update=True)
        if attempt is None or allocation is None:
            raise ValueError("attempt or allocation not found")
        conversion = session.get(BridgeConversionRequest, attempt.conversion_request_id)
        if (
            conversion is None
            or conversion.tenant_id != tenant
            or conversion.request_id != claim_id.hex
            or attempt.stage != "VISION"
            or attempt.state != "OUTCOME_UNKNOWN"
            or attempt.http_status != 429
            or attempt.usage_status != "UNKNOWN"
            or allocation.tenant_id != tenant
            or allocation.state != "HOLD"
            or allocation.retained_micros != expected_micros
            or allocation.calculated_micros is not None
            or allocation.provider_billed_micros is not None
            or budget.held_micros < expected_micros
        ):
            raise ValueError("current HOLD does not match approved evidence")
        entries = {
            entry.operation: entry.amount_micros
            for entry in session.scalars(
                select(BridgeCostEntry).where(BridgeCostEntry.allocation_id == attempt_id)
            )
        }
        if entries != {"RESERVE": allocation.reserved_micros, "HOLD": expected_micros}:
            raise ValueError("unexpected prior ledger entries")
        if session.scalar(
            select(BridgeUsageEvent.id).where(BridgeUsageEvent.attempt_id == attempt_id)
        ):
            raise ValueError("measured usage precludes zero-charge correction")
        correction = AccountingCorrection(
            correction_id=uuid4().hex,
            receipt_id=receipt.receipt_id,
            receipt_digest=accounting_digest(claim.receipt),
            tenant_id=tenant,
            request_digest=receipt.request_digest,
            allocation_id=receipt.allocation_id,
            attempt_id=attempt_id.hex,
            previous_retained_micros=expected_micros,
            released_micros=expected_micros,
            issued_at_ms=int(datetime.now(UTC).timestamp() * 1000),
        )
        result = sign_accounting(correction, key_id, key)
        session.add(
            BridgeAccountingCorrection(
                attempt_id=attempt_id, claim_id=claim_id, envelope=result.model_dump(mode="json")
            )
        )
        session.add(
            BridgeCostEntry(
                allocation_id=attempt_id, operation="RELEASE", amount_micros=expected_micros
            )
        )
        allocation.retained_micros = 0
        allocation.provider_billed_micros = 0
        allocation.state = "RELEASED"
        budget.held_micros -= expected_micros
        return result


def main() -> None:
    """Issue only a specifically approved correction from the Data runtime."""
    from media_bridge.backends import load_secret

    parser = argparse.ArgumentParser(description="Release a confirmed zero-charge Vision HOLD")
    parser.add_argument("--claim-id", type=UUID, required=True)
    parser.add_argument("--attempt-id", type=UUID, required=True)
    parser.add_argument("--expected-micros", type=int, required=True)
    parser.add_argument("--confirm-user-approved-zero-charge", required=True, choices=["yes"])
    args = parser.parse_args()
    key = serialization.load_pem_private_key(
        load_secret("MEDIA_BRIDGE_ACCOUNTING_BRIDGE_PRIVATE_KEY").encode(), password=None
    )
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("accounting signing key must be Ed25519")
    database = Database(
        load_secret("MEDIA_BRIDGE_CONTROL_DATABASE_URL", "MEDIA_BRIDGE_CONTROL_DATABASE_URL_FILE")
    )
    try:
        signed = release_vision_hold(
            database,
            claim_id=args.claim_id,
            attempt_id=args.attempt_id,
            expected_micros=args.expected_micros,
            key_id=os.environ["MEDIA_BRIDGE_ACCOUNTING_BRIDGE_KEY_ID"],
            key=key,
        )
        print(signed.payload["correction_id"], signed.payload["released_micros"])
    finally:
        database.close()


if __name__ == "__main__":
    main()
