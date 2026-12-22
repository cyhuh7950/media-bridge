"""Budgets without a limit and prices without an end date are unlimited."""

from alembic import op
from sqlalchemy import BigInteger, DateTime, text

revision = "0021_unlimited_budget_default"
down_revision = "0020_vision_hold_corrections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "bridge_tenant_budgets", "limit_micros", existing_type=BigInteger(), nullable=True
    )
    op.alter_column(
        "bridge_price_rules", "valid_until", existing_type=DateTime(timezone=True), nullable=True
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM bridge_tenant_budgets WHERE limit_micros IS NULL) "
            "OR EXISTS (SELECT 1 FROM bridge_price_rules WHERE valid_until IS NULL)"
        )
    ):
        raise RuntimeError("unlimited budgets or prices need explicit values before downgrade")
    op.alter_column(
        "bridge_price_rules", "valid_until", existing_type=DateTime(timezone=True), nullable=False
    )
    op.alter_column(
        "bridge_tenant_budgets", "limit_micros", existing_type=BigInteger(), nullable=False
    )
