"""Scope operational events to authenticated tenants and canonical requests."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_operational_event_scope"
down_revision: str | None = "0014_model_no_expiry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for column in ("tenant_id", "canonical_request_digest", "trace_digest"):
        op.add_column("operational_events", sa.Column(column, sa.String(64), nullable=True))
    op.create_index(
        "ix_operational_events_tenant_request",
        "operational_events",
        ["tenant_id", "canonical_request_digest"],
    )


def downgrade() -> None:
    op.drop_index("ix_operational_events_tenant_request", table_name="operational_events")
    for column in ("trace_digest", "canonical_request_digest", "tenant_id"):
        op.drop_column("operational_events", column)
