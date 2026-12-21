"""Redacted Audit and operational Event persistence."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select

from media_bridge_control.db import Database
from media_bridge_control.models import (
    AuditEvent,
    BridgeBudgetAllocation,
    BridgeConversionRequest,
    BridgeProviderAttempt,
    BridgeUsageEvent,
    OperationalEvent,
)
from media_bridge_control.redaction import redact_details


def _safe_code(value: str, *, maximum: int = 64) -> str:
    if len(value) > maximum or re.fullmatch(r"[a-z][a-z0-9_.-]*", value) is None:
        raise ValueError("event identifier is invalid")
    return value


class AuditEventWriter:
    def __init__(self, database: Database) -> None:
        self._database = database

    def write(
        self,
        *,
        actor_id: str | None,
        action: str,
        target_type: str,
        target_id: str | None,
        details: dict[str, object],
    ) -> None:
        safe_action = _safe_code(action)
        safe_target_type = _safe_code(target_type)
        if target_id is not None and len(target_id) > 128:
            raise ValueError("audit target identifier is oversized")
        with self._database.session() as session:
            session.add(
                AuditEvent(
                    id=uuid4(),
                    actor_id=UUID(actor_id) if actor_id is not None else None,
                    action=safe_action,
                    target_type=safe_target_type,
                    target_id=target_id,
                    details=redact_details(details),
                )
            )

    def list(self, *, limit: int = 100) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 500))
        with self._database.session() as session:
            rows = list(
                session.scalars(
                    select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(bounded)
                )
            )
            return [
                {
                    "id": str(row.id),
                    "actor_id": str(row.actor_id) if row.actor_id is not None else None,
                    "action": row.action,
                    "target_type": row.target_type,
                    "target_id": row.target_id,
                    "details": row.details,
                    "created_at": row.created_at.isoformat(),
                }
                for row in rows
            ]


class OperationalEventWriter:
    def __init__(self, database: Database) -> None:
        self._database = database

    def write(
        self,
        *,
        request_id: str,
        event_type: str,
        model_id: str | None,
        policy_version: int | None,
        status_code: str,
        latency_bucket: str | None,
        size_bucket: str | None,
        created_at: datetime,
        tenant_id: str | None = None,
        canonical_request_digest: str | None = None,
        trace_digest: str | None = None,
    ) -> None:
        if len(request_id) > 64 or not request_id:
            raise ValueError("event request identifier is invalid")
        if tenant_id is not None and re.fullmatch(r"client-[A-Za-z0-9_-]{1,32}", tenant_id) is None:
            raise ValueError("event tenant identifier is invalid")
        if (canonical_request_digest is None) != (trace_digest is None):
            raise ValueError("event request correlation is incomplete")
        if canonical_request_digest is not None and (
            tenant_id is None
            or re.fullmatch(r"[0-9a-f]{64}", canonical_request_digest) is None
            or re.fullmatch(r"[0-9a-f]{64}", trace_digest or "") is None
        ):
            raise ValueError("event request correlation is invalid")
        with self._database.session() as session:
            session.add(
                OperationalEvent(
                    id=uuid4(),
                    request_id=request_id,
                    tenant_id=tenant_id,
                    canonical_request_digest=canonical_request_digest,
                    trace_digest=trace_digest,
                    event_type=_safe_code(event_type),
                    model_id=model_id,
                    policy_version=policy_version,
                    status_code=_safe_code(status_code),
                    latency_bucket=_safe_code(latency_bucket) if latency_bucket else None,
                    size_bucket=_safe_code(size_bucket) if size_bucket else None,
                    created_at=created_at,
                )
            )

    def list(self, *, limit: int = 100) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 500))
        with self._database.session() as session:
            rows = list(
                session.scalars(
                    select(OperationalEvent)
                    .order_by(OperationalEvent.created_at.desc())
                    .limit(bounded)
                )
            )
            return [
                {
                    "request_id": row.request_id,
                    "tenant_id": row.tenant_id,
                    "canonical_request_digest": row.canonical_request_digest,
                    "trace_digest": row.trace_digest,
                    "event_type": row.event_type,
                    "model_id": row.model_id,
                    "policy_version": row.policy_version,
                    "status_code": row.status_code,
                    "latency_bucket": row.latency_bucket,
                    "size_bucket": row.size_bucket,
                    "created_at": row.created_at.isoformat(),
                }
                for row in rows
            ]


class ProviderAccountingReader:
    """Redacted read-only execution view for existing management roles."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def list(self, *, limit: int = 100) -> list[dict[str, Any]]:
        with self._database.session() as session:
            rows = session.execute(
                select(BridgeConversionRequest, BridgeProviderAttempt, BridgeBudgetAllocation)
                .join(
                    BridgeProviderAttempt,
                    BridgeProviderAttempt.conversion_request_id == BridgeConversionRequest.id,
                )
                .outerjoin(
                    BridgeBudgetAllocation,
                    BridgeBudgetAllocation.attempt_id == BridgeProviderAttempt.id,
                )
                .order_by(BridgeProviderAttempt.sent_at.desc(), BridgeProviderAttempt.id)
                .limit(max(1, min(limit, 500)))
            ).all()
            result = []
            for request, attempt, allocation in rows:
                usage = {
                    row.metric: row.value
                    for row in session.scalars(
                        select(BridgeUsageEvent).where(BridgeUsageEvent.attempt_id == attempt.id)
                    )
                }
                result.append(
                    {
                        "tenant_id": request.tenant_id,
                        "request_digest": request.canonical_request_digest,
                        "attempt_id": str(attempt.id),
                        "stage": attempt.stage,
                        "provider_id": attempt.provider_id,
                        "model_id": attempt.model_id,
                        "state": attempt.state,
                        "usage_status": attempt.usage_status,
                        "usage": usage,
                        "price_version": allocation.price_version if allocation else None,
                        "accounting_state": allocation.state if allocation else "UNPRICED",
                        "reserved_micros": allocation.reserved_micros if allocation else None,
                        "calculated_micros": allocation.calculated_micros if allocation else None,
                        "provider_billed_micros": allocation.provider_billed_micros
                        if allocation
                        else None,
                        "retained_micros": allocation.retained_micros if allocation else None,
                        "sent_at": attempt.sent_at.isoformat(),
                    }
                )
            return result
