"""Durable one-time accounted conversion reservation and signed receipt."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0018_bridge_accounted_requests"
down_revision: str | None = "0017_bridge_attempt_accounting"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("bridge_tenant_budgets", sa.Column("organization_id", sa.String(64)))
    op.add_column("bridge_tenant_budgets", sa.Column("project_id", sa.String(64)))
    op.create_table(
        "bridge_accounted_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.String(64),
            sa.ForeignKey("bridge_tenant_budgets.tenant_id"),
            nullable=False,
        ),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("idempotency_digest", sa.String(64), nullable=False),
        sa.Column("binding_digest", sa.String(64), nullable=False),
        sa.Column("ticket_digest", sa.String(64), nullable=False),
        sa.Column("quote_digest", sa.String(64), nullable=False),
        sa.Column("allocation_id", sa.String(64), nullable=False),
        sa.Column("nonce_digest", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("project_id", sa.String(64), nullable=False),
        sa.Column("cap_micros", sa.BigInteger(), nullable=False),
        sa.Column("unclaimed_micros", sa.BigInteger(), nullable=False),
        sa.Column("price_stages", JSONB(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("receipt", JSONB()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("tenant_id", "idempotency_digest"),
        sa.UniqueConstraint("tenant_id", "request_digest"),
        sa.UniqueConstraint("tenant_id", "ticket_digest"),
        sa.UniqueConstraint("tenant_id", "nonce_digest"),
        sa.UniqueConstraint("tenant_id", "allocation_id"),
        sa.CheckConstraint(
            "cap_micros >= 0 AND unclaimed_micros >= 0 AND unclaimed_micros <= cap_micros"
        ),
    )


def downgrade() -> None:
    op.drop_table("bridge_accounted_requests")
    op.drop_column("bridge_tenant_budgets", "project_id")
    op.drop_column("bridge_tenant_budgets", "organization_id")
