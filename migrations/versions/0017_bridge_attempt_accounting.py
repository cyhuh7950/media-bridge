"""Immutable price rules, tenant budget and per-attempt cost evidence."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0017_bridge_attempt_accounting"
down_revision: str | None = "0016_bridge_provider_usage"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bridge_price_rules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("provider_id", sa.String(64), nullable=False),
        sa.Column("model_id", sa.String(128), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("metric", sa.String(32), nullable=False),
        sa.Column("rate_numerator", sa.BigInteger(), nullable=False),
        sa.Column("rate_denominator", sa.BigInteger(), nullable=False),
        sa.Column("max_quantity", sa.BigInteger(), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider_id", "model_id", "version", "metric"),
        sa.CheckConstraint("rate_numerator >= 0 AND rate_denominator > 0 AND max_quantity > 0"),
    )
    op.create_table(
        "bridge_tenant_budgets",
        sa.Column("tenant_id", sa.String(64), primary_key=True),
        sa.Column("limit_micros", sa.BigInteger(), nullable=False),
        sa.Column("held_micros", sa.BigInteger(), nullable=False),
        sa.Column("spent_micros", sa.BigInteger(), nullable=False),
        sa.Column("blocked", sa.Boolean(), nullable=False),
        sa.CheckConstraint("limit_micros >= 0 AND held_micros >= 0 AND spent_micros >= 0"),
    )
    op.create_table(
        "bridge_budget_allocations",
        sa.Column(
            "attempt_id", sa.Uuid(), sa.ForeignKey("bridge_provider_attempts.id"), primary_key=True
        ),
        sa.Column(
            "tenant_id",
            sa.String(64),
            sa.ForeignKey("bridge_tenant_budgets.tenant_id"),
            nullable=False,
        ),
        sa.Column("price_version", sa.String(64), nullable=False),
        sa.Column("price_rules", JSONB(), nullable=False),
        sa.Column("reserved_micros", sa.BigInteger(), nullable=False),
        sa.Column("retained_micros", sa.BigInteger(), nullable=False),
        sa.Column("calculated_micros", sa.BigInteger()),
        sa.Column("provider_billed_micros", sa.BigInteger()),
        sa.Column("state", sa.String(16), nullable=False),
        sa.CheckConstraint("reserved_micros >= 0 AND retained_micros >= 0"),
        sa.CheckConstraint("state IN ('RESERVED', 'SETTLED', 'RELEASED', 'HOLD', 'OVER_CAP')"),
    )
    op.create_table(
        "bridge_cost_entries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "allocation_id",
            sa.Uuid(),
            sa.ForeignKey("bridge_budget_allocations.attempt_id"),
            nullable=False,
        ),
        sa.Column("operation", sa.String(16), nullable=False),
        sa.Column("amount_micros", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("allocation_id", "operation"),
        sa.CheckConstraint("amount_micros >= 0"),
    )


def downgrade() -> None:
    op.drop_table("bridge_cost_entries")
    op.drop_table("bridge_budget_allocations")
    op.drop_table("bridge_tenant_budgets")
    op.drop_table("bridge_price_rules")
