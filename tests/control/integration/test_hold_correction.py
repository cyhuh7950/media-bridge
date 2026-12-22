from datetime import UTC, datetime
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import select

from media_bridge.accounting_v1 import (
    AccountingReceipt,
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
)
from media_bridge_gateway.accounted_v2 import AccountedV2Service
from media_bridge_gateway.hold_correction import release_vision_hold


def test_signed_zero_charge_correction_preserves_original_and_is_idempotent(migrated_postgres):
    db = Database(migrated_postgres)
    key = Ed25519PrivateKey.generate()
    claim_id, attempt_id, conversion_id = uuid4(), uuid4(), uuid4()
    tenant = "client-test"
    digest = "a" * 64
    amount = 19815
    receipt = AccountingReceipt(
        receipt_id=claim_id.hex,
        tenant_id=tenant,
        request_digest=digest,
        trace_digest=digest,
        binding_digest=digest,
        quote_digest=digest,
        ticket_digest=digest,
        allocation_id="parent",
        policy_revision=1,
        cap_micros=amount,
        state="HOLD",
        prepared_digest=None,
        calculated_micros=None,
        retained_micros=amount,
        issued_at_ms=1,
        expires_at_ms=2,
        attempts=[
            {
                "attempt_id": attempt_id.hex,
                "stage": "VISION",
                "state": "HOLD",
                "usage_status": "UNKNOWN",
                "retained_micros": amount,
                "calculated_micros": None,
                "provider_billed_micros": None,
            }
        ],
    )
    original = sign_accounting(receipt, "bridge", key).model_dump(mode="json")
    try:
        with db.session() as session:
            session.add(
                BridgeTenantBudget(
                    tenant_id=tenant,
                    limit_micros=50000,
                    held_micros=amount,
                    spent_micros=10000,
                )
            )
            session.add(
                BridgeConversionRequest(
                    id=conversion_id,
                    tenant_id=tenant,
                    request_id=claim_id.hex,
                    canonical_request_digest=digest,
                    trace_digest=digest,
                    mode="eoul",
                    policy_version=1,
                )
            )
            session.flush()
            session.add(
                BridgeAccountedRequest(
                    id=claim_id,
                    tenant_id=tenant,
                    request_digest=digest,
                    idempotency_digest=digest,
                    binding_digest=digest,
                    ticket_digest=digest,
                    quote_digest=digest,
                    allocation_id="parent",
                    nonce_digest=digest,
                    organization_id="org",
                    project_id="project",
                    cap_micros=amount,
                    unclaimed_micros=0,
                    price_stages=[],
                    expires_at=datetime.now(UTC),
                    receipt=original,
                )
            )
            session.add(
                BridgeProviderAttempt(
                    id=attempt_id,
                    conversion_request_id=conversion_id,
                    sequence=1,
                    stage="VISION",
                    provider_id="vision",
                    model_id="vision-model",
                    asset_digest=digest,
                    asset_bytes=1,
                    state="OUTCOME_UNKNOWN",
                    usage_status="UNKNOWN",
                    http_status=429,
                )
            )
            session.flush()
            session.add(
                BridgeBudgetAllocation(
                    attempt_id=attempt_id,
                    tenant_id=tenant,
                    price_version="v1",
                    price_rules=[],
                    reserved_micros=amount,
                    retained_micros=amount,
                    state="HOLD",
                )
            )
            session.flush()
            for operation in ("RESERVE", "HOLD"):
                session.add(
                    BridgeCostEntry(
                        allocation_id=attempt_id,
                        operation=operation,
                        amount_micros=amount,
                    )
                )
        args = dict(claim_id=claim_id, attempt_id=attempt_id, key_id="bridge", key=key)
        with pytest.raises(ValueError):
            release_vision_hold(db, expected_micros=amount - 1, **args)
        with pytest.raises(ValueError):
            release_vision_hold(
                db, expected_micros=amount, **{**args, "key": Ed25519PrivateKey.generate()}
            )
        result = release_vision_hold(db, expected_micros=amount, **args)
        assert release_vision_hold(db, expected_micros=amount, **args) == result
        verify_accounting(result, {"bridge": key.public_key()})
        assert result.payload["receipt_digest"] == accounting_digest(original)
        assert result.payload["released_micros"] == amount
        assert result.payload["provider_billed_micros"] == 0
        with db.session() as session:
            assert session.get(BridgeAccountedRequest, claim_id).receipt == original
            assert session.get(BridgeTenantBudget, tenant).held_micros == 0
            assert session.get(BridgeTenantBudget, tenant).spent_micros == 10000
            allocation = session.get(BridgeBudgetAllocation, attempt_id)
            assert allocation.state == "RELEASED" and allocation.retained_micros == 0
            assert allocation.calculated_micros is None and allocation.provider_billed_micros == 0
            assert session.get(BridgeProviderAttempt, attempt_id).usage_status == "UNKNOWN"
            assert len(list(session.scalars(select(BridgeAccountingCorrection)))) == 1
            entries = {
                x.operation: x.amount_micros for x in session.scalars(select(BridgeCostEntry))
            }
            assert entries == {"RESERVE": amount, "HOLD": amount, "RELEASE": amount}
        service = AccountedV2Service(
            db,
            bridge_key_id="bridge",
            bridge_key=key,
            ticket_keys={},
            ocr_provider="ocr",
            vision_provider=None,
            vision_model=None,
        )
        assert service.receipt(digest, tenant)["receipt"] == original
        assert service.corrections(digest, tenant)["corrections"] == [
            result.model_dump(mode="json")
        ]
        assert service.corrections(digest, "other") == {"state": "NOT_FOUND", "corrections": []}
    finally:
        db.close()
