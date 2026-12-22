"""Immutable signed corrections for confirmed zero-charge Vision HOLD attempts."""

from alembic import op
from sqlalchemy import Column, DateTime, ForeignKey, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB

revision = "0020_vision_hold_corrections"
down_revision = "0019_accounted_receipt_recovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bridge_accounting_corrections",
        Column("attempt_id", Uuid(), ForeignKey("bridge_provider_attempts.id"), primary_key=True),
        Column("claim_id", Uuid(), ForeignKey("bridge_accounted_requests.id"), nullable=False),
        Column("envelope", JSONB(), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )


def downgrade() -> None:
    if op.get_bind().scalar(text("SELECT count(*) FROM bridge_accounting_corrections")):
        raise RuntimeError("signed accounting corrections must be preserved")
    op.drop_table("bridge_accounting_corrections")
