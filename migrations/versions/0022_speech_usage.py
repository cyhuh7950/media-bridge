"""Record what speech-to-text engines used, and an optional longest audio per engine."""

import sqlalchemy as sa
from alembic import op

revision = "0022_speech_usage"
down_revision = "0021_unlimited_budget_default"
branch_labels = None
depends_on = None

_TABLE = "bridge_provider_attempts"
_STAGE_CHECK = "ck_bridge_provider_attempts_stage"


def upgrade() -> None:
    # 0016 left the check unnamed, so ask the catalog what the database called it.
    current = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT c.conname FROM pg_constraint c "
                "JOIN pg_attribute a ON a.attrelid = c.conrelid AND c.conkey = ARRAY[a.attnum] "
                "WHERE c.conrelid = to_regclass(:name) AND c.contype = 'c' "
                "AND a.attname = 'stage'"
            ),
            {"name": _TABLE},
        )
        .scalar_one()
    )
    op.drop_constraint(current, _TABLE, type_="check")
    op.create_check_constraint(_STAGE_CHECK, _TABLE, "stage IN ('OCR', 'VISION', 'STT')")
    op.add_column("providers", sa.Column("max_audio_seconds", sa.Integer(), nullable=True))


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM bridge_provider_attempts WHERE stage = 'STT')")
    ):
        raise RuntimeError("recorded speech attempts cannot be kept after downgrade")
    op.drop_column("providers", "max_audio_seconds")
    op.drop_constraint(_STAGE_CHECK, _TABLE, type_="check")
    op.create_check_constraint(
        "bridge_provider_attempts_stage_check", _TABLE, "stage IN ('OCR', 'VISION')"
    )
