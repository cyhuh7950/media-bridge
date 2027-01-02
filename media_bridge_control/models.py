"""SQLAlchemy models for non-sensitive Control Plane persistence."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Role(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin', 'operator', 'viewer')"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(128), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    totp_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    totp_secret_ciphertext: Mapped[str | None] = mapped_column(Text)
    recovery_email: Mapped[str | None] = mapped_column(String(320))
    role: Mapped[str] = mapped_column(String(16))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class RecoveryCode(Base):
    __tablename__ = "recovery_codes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    code_digest: Mapped[str] = mapped_column(String(128), unique=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class BootstrapToken(Base):
    __tablename__ = "bootstrap_tokens"

    selector: Mapped[str] = mapped_column(String(32), primary_key=True)
    token_digest: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AdminSession(Base):
    __tablename__ = "admin_sessions"

    selector: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_digest: Mapped[str] = mapped_column(String(128))
    csrf_digest: Mapped[str] = mapped_column(String(128))
    previous_csrf_digest: Mapped[str | None] = mapped_column(String(128))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ClientCredential(Base):
    __tablename__ = "client_credentials"

    selector: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    credential_digest: Mapped[str] = mapped_column(String(128))
    scopes: Mapped[list[str]] = mapped_column(JSONB)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Connection(Base):
    __tablename__ = "connections"
    __table_args__ = (
        CheckConstraint(
            "credential_secret_ref_kind IN ('env', 'docker_secret', 'external')"
        ),
        CheckConstraint("status IN ('untested', 'ready', 'failed', 'revoked')"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    gateway_url: Mapped[str] = mapped_column(String(2_048))
    credential_secret_ref_kind: Mapped[str] = mapped_column(String(32))
    credential_secret_ref_identifier: Mapped[str] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(16), default="untested")
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Provider(Base):
    __tablename__ = "providers"
    __table_args__ = (
        CheckConstraint("kind IN ('ocr', 'vision', 'analysis', 'llm')"),
        CheckConstraint("secret_ref_kind IN ('env', 'docker_secret', 'external', 'db')"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    alias: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    kind: Mapped[str] = mapped_column(String(16))
    catalog_id: Mapped[str | None] = mapped_column(String(128))
    model_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    endpoint: Mapped[str] = mapped_column(String(2048))
    protocol: Mapped[str | None] = mapped_column(String(64))
    capabilities: Mapped[list[str]] = mapped_column(JSONB, default=list)
    secret_ref_kind: Mapped[str] = mapped_column(String(32))
    secret_ref_identifier: Mapped[str] = mapped_column(String(255))
    encrypted_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    reasoning_effort: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # Speech engines only. No value means no limit.
    max_audio_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    updated_by: Mapped[str | None] = mapped_column(String(128), nullable=True)


class RoutingProfile(Base):
    __tablename__ = "routing_profiles"
    __table_args__ = (
        CheckConstraint("strategy IN ('priority', 'fallback', 'health', 'cost')"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    analysis_provider_ids: Mapped[list[str]] = mapped_column(JSONB)
    llm_provider_ids: Mapped[list[str]] = mapped_column(JSONB)
    strategy: Mapped[str] = mapped_column(String(16), default="priority")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    updated_by: Mapped[str | None] = mapped_column(String(128), nullable=True)


class ModelCapability(Base):
    __tablename__ = "model_capabilities"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    provider_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("providers.id"), nullable=True
    )
    routing_profile_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("routing_profiles.id"), nullable=True
    )
    model_id: Mapped[str] = mapped_column(String(128), unique=True)
    aliases: Mapped[list[str]] = mapped_column(JSONB, default=list)
    input_modalities: Mapped[list[str]] = mapped_column(JSONB)
    evidence: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    pdf_passthrough_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    reasoning_effort: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    updated_by: Mapped[str | None] = mapped_column(String(128), nullable=True)


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    updated_by: Mapped[str | None] = mapped_column(String(128), nullable=True)


class ConfigDraft(Base):
    __tablename__ = "config_drafts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SigningKey(Base):
    __tablename__ = "signing_keys"

    key_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    algorithm: Mapped[str] = mapped_column(String(32))
    public_key: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Snapshot(Base):
    __tablename__ = "snapshots"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    version: Mapped[int] = mapped_column(Integer, unique=True)
    schema_version: Mapped[str] = mapped_column(String(64))
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    digest: Mapped[str] = mapped_column(String(128))
    signature: Mapped[str] = mapped_column(Text)
    key_id: Mapped[str] = mapped_column(ForeignKey("signing_keys.key_id"))
    source_draft_id: Mapped[UUID | None] = mapped_column(ForeignKey("config_drafts.id"))
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(64))
    target_type: Mapped[str] = mapped_column(String(64))
    target_id: Mapped[str | None] = mapped_column(String(128))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class OperationalEvent(Base):
    __tablename__ = "operational_events"
    __table_args__ = (
        Index("ix_operational_events_created_at", "created_at"),
        Index("ix_operational_events_tenant_request", "tenant_id", "canonical_request_digest"),
        UniqueConstraint("request_id", "event_type"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    request_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str | None] = mapped_column(String(64))
    canonical_request_digest: Mapped[str | None] = mapped_column(String(64))
    trace_digest: Mapped[str | None] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(64))
    model_id: Mapped[str | None] = mapped_column(String(128))
    policy_version: Mapped[int | None] = mapped_column(Integer)
    status_code: Mapped[str] = mapped_column(String(64))
    latency_bucket: Mapped[str | None] = mapped_column(String(32))
    size_bucket: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class BridgeConversionRequest(Base):
    __tablename__ = "bridge_conversion_requests"
    __table_args__ = (UniqueConstraint("tenant_id", "request_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[str] = mapped_column(String(64))
    request_id: Mapped[str] = mapped_column(String(64))
    canonical_request_digest: Mapped[str] = mapped_column(String(64))
    trace_digest: Mapped[str] = mapped_column(String(64))
    binding_digest: Mapped[str | None] = mapped_column(String(64))
    mode: Mapped[str] = mapped_column(String(32))
    policy_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BridgeProviderAttempt(Base):
    __tablename__ = "bridge_provider_attempts"
    __table_args__ = (
        UniqueConstraint("conversion_request_id", "sequence"),
        CheckConstraint(
            "stage IN ('OCR', 'VISION', 'STT')", name="ck_bridge_provider_attempts_stage"
        ),
        CheckConstraint("state IN ('SEND_STARTED', 'NOT_SENT', 'CONFIRMED_SUCCESS', "
                        "'CONFIRMED_FAILURE', 'OUTCOME_UNKNOWN')"),
        CheckConstraint("usage_status IN ('MEASURED', 'PARTIAL', 'UNKNOWN')"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    conversion_request_id: Mapped[UUID] = mapped_column(ForeignKey("bridge_conversion_requests.id"))
    sequence: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String(16))
    provider_id: Mapped[str] = mapped_column(String(64))
    model_id: Mapped[str] = mapped_column(String(128))
    asset_digest: Mapped[str] = mapped_column(String(64))
    asset_bytes: Mapped[int] = mapped_column(BigInteger)
    state: Mapped[str] = mapped_column(String(32))
    usage_status: Mapped[str] = mapped_column(String(16))
    http_status: Mapped[int | None] = mapped_column(Integer)
    status_code: Mapped[str | None] = mapped_column(String(64))
    provider_request_digest: Mapped[str | None] = mapped_column(String(64))
    provider_response_digest: Mapped[str | None] = mapped_column(String(64))
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BridgeUsageEvent(Base):
    __tablename__ = "bridge_usage_events"
    __table_args__ = (
        UniqueConstraint("attempt_id", "metric", "source"),
        CheckConstraint("value >= 0"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("bridge_provider_attempts.id"))
    metric: Mapped[str] = mapped_column(String(32))
    unit: Mapped[str] = mapped_column(String(16))
    value: Mapped[int] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(String(32))
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class BridgePriceRule(Base):
    __tablename__ = "bridge_price_rules"
    __table_args__ = (
        UniqueConstraint("provider_id", "model_id", "version", "metric"),
        CheckConstraint("rate_numerator >= 0 AND rate_denominator > 0 AND max_quantity > 0"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    provider_id: Mapped[str] = mapped_column(String(64))
    model_id: Mapped[str] = mapped_column(String(128))
    version: Mapped[str] = mapped_column(String(64))
    metric: Mapped[str] = mapped_column(String(32))
    rate_numerator: Mapped[int] = mapped_column(BigInteger)
    rate_denominator: Mapped[int] = mapped_column(BigInteger)
    max_quantity: Mapped[int] = mapped_column(BigInteger)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # No end date means the price stays current.
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BridgeTenantBudget(Base):
    __tablename__ = "bridge_tenant_budgets"
    __table_args__ = (
        CheckConstraint("limit_micros >= 0 AND held_micros >= 0 AND spent_micros >= 0"),
    )

    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str | None] = mapped_column(String(64))
    project_id: Mapped[str | None] = mapped_column(String(64))
    # No limit means unlimited; a limit is optional and set only on request.
    limit_micros: Mapped[int | None] = mapped_column(BigInteger)
    held_micros: Mapped[int] = mapped_column(BigInteger, default=0)
    spent_micros: Mapped[int] = mapped_column(BigInteger, default=0)
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)


class BridgeBudgetAllocation(Base):
    __tablename__ = "bridge_budget_allocations"
    __table_args__ = (
        CheckConstraint("reserved_micros >= 0 AND retained_micros >= 0"),
        CheckConstraint("state IN ('RESERVED', 'SETTLED', 'RELEASED', 'HOLD', 'OVER_CAP')"),
    )

    attempt_id: Mapped[UUID] = mapped_column(
        ForeignKey("bridge_provider_attempts.id"), primary_key=True
    )
    tenant_id: Mapped[str] = mapped_column(ForeignKey("bridge_tenant_budgets.tenant_id"))
    price_version: Mapped[str] = mapped_column(String(64))
    price_rules: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    reserved_micros: Mapped[int] = mapped_column(BigInteger)
    retained_micros: Mapped[int] = mapped_column(BigInteger)
    calculated_micros: Mapped[int | None] = mapped_column(BigInteger)
    provider_billed_micros: Mapped[int | None] = mapped_column(BigInteger)
    state: Mapped[str] = mapped_column(String(16))


class BridgeCostEntry(Base):
    __tablename__ = "bridge_cost_entries"
    __table_args__ = (
        UniqueConstraint("allocation_id", "operation"),
        CheckConstraint("amount_micros >= 0"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    allocation_id: Mapped[UUID] = mapped_column(ForeignKey("bridge_budget_allocations.attempt_id"))
    operation: Mapped[str] = mapped_column(String(16))
    amount_micros: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BridgeAccountedRequest(Base):
    __tablename__ = "bridge_accounted_requests"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_digest"),
        UniqueConstraint("tenant_id", "request_digest"),
        UniqueConstraint("tenant_id", "ticket_digest"),
        UniqueConstraint("tenant_id", "nonce_digest"),
        UniqueConstraint("tenant_id", "allocation_id"),
        CheckConstraint(
            "cap_micros >= 0 AND unclaimed_micros >= 0 AND unclaimed_micros <= cap_micros"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("bridge_tenant_budgets.tenant_id"))
    request_digest: Mapped[str] = mapped_column(String(64))
    idempotency_digest: Mapped[str] = mapped_column(String(64))
    binding_digest: Mapped[str] = mapped_column(String(64))
    ticket_digest: Mapped[str] = mapped_column(String(64))
    quote_digest: Mapped[str] = mapped_column(String(64))
    allocation_id: Mapped[str] = mapped_column(String(64))
    nonce_digest: Mapped[str] = mapped_column(String(64))
    organization_id: Mapped[str] = mapped_column(String(64))
    project_id: Mapped[str] = mapped_column(String(64))
    cap_micros: Mapped[int] = mapped_column(BigInteger)
    unclaimed_micros: Mapped[int] = mapped_column(BigInteger)
    price_stages: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    quote_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    ticket_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    receipt: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BridgeAccountingCorrection(Base):
    __tablename__ = "bridge_accounting_corrections"

    attempt_id: Mapped[UUID] = mapped_column(
        ForeignKey("bridge_provider_attempts.id"), primary_key=True
    )
    claim_id: Mapped[UUID] = mapped_column(ForeignKey("bridge_accounted_requests.id"))
    envelope: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
