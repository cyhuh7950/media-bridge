"""Preserve the verified accounting bindings needed for receipt recovery."""

from alembic import op
from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB

revision = "0019_accounted_receipt_recovery"
down_revision = "0018_bridge_accounted_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("bridge_accounted_requests", Column("quote_payload", JSONB()))
    op.add_column("bridge_accounted_requests", Column("ticket_payload", JSONB()))


def downgrade() -> None:
    op.drop_column("bridge_accounted_requests", "ticket_payload")
    op.drop_column("bridge_accounted_requests", "quote_payload")
