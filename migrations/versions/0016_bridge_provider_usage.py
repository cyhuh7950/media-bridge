"""Durable conversion and provider usage evidence."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_bridge_provider_usage"
down_revision: str | None = "0015_operational_event_scope"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bridge_conversion_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("canonical_request_digest", sa.String(64), nullable=False),
        sa.Column("trace_digest", sa.String(64), nullable=False),
        sa.Column("binding_digest", sa.String(64)),
        sa.Column("mode", sa.String(32), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("tenant_id", "request_id"),
    )
    op.create_table(
        "bridge_provider_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "conversion_request_id",
            sa.Uuid(),
            sa.ForeignKey("bridge_conversion_requests.id"),
            nullable=False,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(16), nullable=False),
        sa.Column("provider_id", sa.String(64), nullable=False),
        sa.Column("model_id", sa.String(128), nullable=False),
        sa.Column("asset_digest", sa.String(64), nullable=False),
        sa.Column("asset_bytes", sa.BigInteger(), nullable=False),
        sa.Column("state", sa.String(32), nullable=False),
        sa.Column("usage_status", sa.String(16), nullable=False),
        sa.Column("http_status", sa.Integer()),
        sa.Column("status_code", sa.String(64)),
        sa.Column("provider_request_digest", sa.String(64)),
        sa.Column("provider_response_digest", sa.String(64)),
        sa.Column(
            "sent_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("conversion_request_id", "sequence"),
        sa.CheckConstraint("stage IN ('OCR', 'VISION')"),
        sa.CheckConstraint(
            "state IN ('SEND_STARTED', 'NOT_SENT', 'CONFIRMED_SUCCESS', "
            "'CONFIRMED_FAILURE', 'OUTCOME_UNKNOWN')"
        ),
        sa.CheckConstraint("usage_status IN ('MEASURED', 'PARTIAL', 'UNKNOWN')"),
    )
    op.create_table(
        "bridge_usage_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "attempt_id", sa.Uuid(), sa.ForeignKey("bridge_provider_attempts.id"), nullable=False
        ),
        sa.Column("metric", sa.String(32), nullable=False),
        sa.Column("unit", sa.String(16), nullable=False),
        sa.Column("value", sa.BigInteger(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column(
            "observed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("attempt_id", "metric", "source"),
        sa.CheckConstraint("value >= 0"),
    )


def downgrade() -> None:
    op.drop_table("bridge_usage_events")
    op.drop_table("bridge_provider_attempts")
    op.drop_table("bridge_conversion_requests")
