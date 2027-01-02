from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

ROOT = Path(__file__).resolve().parents[3]
EXPECTED_TABLES = {
    "admin_sessions",
    "audit_events",
    "bootstrap_tokens",
    "client_credentials",
    "connections",
    "config_drafts",
    "model_capabilities",
    "operational_events",
    "bridge_conversion_requests",
    "bridge_provider_attempts",
    "bridge_usage_events",
    "bridge_price_rules",
    "bridge_tenant_budgets",
    "bridge_budget_allocations",
    "bridge_cost_entries",
    "bridge_accounting_corrections",
    "policies",
    "providers",
    "routing_profiles",
    "recovery_codes",
    "signing_keys",
    "snapshots",
    "users",
}


def _config(database_url: str) -> Config:
    config = Config(str(ROOT / "migrations" / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def test_fresh_upgrade_creates_control_plane_schema(clean_postgres: str) -> None:
    command.upgrade(_config(clean_postgres), "head")

    engine = create_engine(clean_postgres)
    assert set(inspect(engine).get_table_names()) >= EXPECTED_TABLES
    provider_columns = {column["name"] for column in inspect(engine).get_columns("providers")}
    with engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
    engine.dispose()
    assert revision == "0022_speech_usage"
    assert {
        "catalog_id",
        "protocol",
        "capabilities",
        "encrypted_api_key",
        "reasoning_effort",
        "alias",
        "max_audio_seconds",
    } <= provider_columns


def test_migration_round_trip_is_reversible(clean_postgres: str) -> None:
    config = _config(clean_postgres)
    command.upgrade(config, "head")
    command.downgrade(config, "base")

    engine = create_engine(clean_postgres)
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    engine.dispose()
    command.upgrade(config, "head")
    engine = create_engine(clean_postgres)
    assert set(inspect(engine).get_table_names()) >= EXPECTED_TABLES
    engine.dispose()


def test_legacy_provider_gets_null_effort_when_migration_is_applied(clean_postgres: str) -> None:
    config = _config(clean_postgres)
    command.upgrade(config, "0008_model_provider")
    engine = create_engine(clean_postgres)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO providers "
                "(id, name, kind, endpoint, secret_ref_kind, secret_ref_identifier, "
                "capabilities, enabled) VALUES "
                "('00000000-0000-0000-0000-000000000021', 'legacy-provider', 'llm', "
                "'https://provider.test/v1', 'env', 'PROVIDER_KEY', '[]'::jsonb, true)"
            )
        )
    engine.dispose()

    command.upgrade(config, "head")
    engine = create_engine(clean_postgres)
    with engine.connect() as connection:
        effort = connection.scalar(
            text(
                "SELECT reasoning_effort FROM providers "
                "WHERE name = 'legacy-provider'"
            )
        )
    engine.dispose()
    assert effort is None

    command.downgrade(config, "0008_model_provider")
    command.upgrade(config, "head")


def test_user_identity_is_unique_and_snapshot_rows_are_immutable(clean_postgres: str) -> None:
    command.upgrade(_config(clean_postgres), "head")
    engine = create_engine(clean_postgres)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users "
                "(id, username, password_hash, role, is_active) "
                "VALUES ('00000000-0000-0000-0000-000000000001', "
                "'admin', 'hash', 'admin', true)"
            )
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users "
                "(id, username, password_hash, role, is_active) "
                "VALUES ('00000000-0000-0000-0000-000000000002', "
                "'admin', 'hash', 'viewer', true)"
            )
        )

    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO signing_keys "
                "(key_id, algorithm, public_key) "
                "VALUES ('test-key', 'ed25519', 'public')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO snapshots "
                "(id, version, schema_version, body, digest, signature, key_id) "
                "VALUES ('00000000-0000-0000-0000-000000000010', 1, "
                "'media-bridge-config/v1', '{}'::jsonb, 'sha256:test', "
                "'ed25519:test', 'test-key')"
            )
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("UPDATE snapshots SET digest = 'sha256:changed' WHERE version = 1")
        )
    engine.dispose()


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO bridge_tenant_budgets (tenant_id, held_micros, spent_micros, blocked) "
        "VALUES ('unlimited', 0, 0, false)",
        "INSERT INTO bridge_price_rules (id, provider_id, model_id, version, metric, "
        "rate_numerator, rate_denominator, max_quantity, valid_from) VALUES "
        "('00000000-0000-0000-0000-000000000031', 'p', 'm', 'v', 'pages', 1, 1, 1, now())",
    ],
)
def test_unlimited_defaults_are_storable_and_block_downgrade(
    clean_postgres: str, statement: str
) -> None:
    config = _config(clean_postgres)
    command.upgrade(config, "head")
    engine = create_engine(clean_postgres)
    with engine.begin() as connection:
        connection.execute(text(statement))
    engine.dispose()

    with pytest.raises(RuntimeError, match="unlimited"):
        command.downgrade(config, "0020_vision_hold_corrections")


ADD_ATTEMPT = (
    "INSERT INTO bridge_conversion_requests (id, tenant_id, request_id, canonical_request_digest, "
    "trace_digest, mode, policy_version) VALUES "
    "('00000000-0000-0000-0000-000000000041', 't', 'r', 'd', 'd', 'plain', 1)",
    "INSERT INTO bridge_provider_attempts (id, conversion_request_id, sequence, stage, "
    "provider_id, model_id, asset_digest, asset_bytes, state, usage_status) VALUES "
    "('00000000-0000-0000-0000-000000000042', '00000000-0000-0000-0000-000000000041', 1, "
    "'{stage}', 'p', 'm', 'd', 1, 'SEND_STARTED', 'UNKNOWN')",
)


def _add_attempt(database_url: str, stage: str) -> None:
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            for statement in ADD_ATTEMPT:
                connection.execute(text(statement.format(stage=stage)))
    finally:
        engine.dispose()


def _stage_checks(database_url: str) -> dict[str | None, str]:
    engine = create_engine(database_url)
    checks = inspect(engine).get_check_constraints("bridge_provider_attempts")
    engine.dispose()
    return {check["name"]: check["sqltext"] for check in checks if "OCR" in check["sqltext"]}


def test_speech_attempts_are_storable_and_block_downgrade(clean_postgres: str) -> None:
    config = _config(clean_postgres)
    command.upgrade(config, "0021_unlimited_budget_default")
    with pytest.raises(IntegrityError):
        _add_attempt(clean_postgres, "STT")

    command.upgrade(config, "head")
    assert list(_stage_checks(clean_postgres)) == ["ck_bridge_provider_attempts_stage"]
    with pytest.raises(IntegrityError):
        _add_attempt(clean_postgres, "OTHER")
    _add_attempt(clean_postgres, "STT")

    with pytest.raises(RuntimeError, match="speech"):
        command.downgrade(config, "0021_unlimited_budget_default")
    assert "STT" in _stage_checks(clean_postgres)["ck_bridge_provider_attempts_stage"]


def test_speech_migration_finds_a_renamed_check_and_keeps_old_attempts(
    clean_postgres: str,
) -> None:
    config = _config(clean_postgres)
    command.upgrade(config, "0021_unlimited_budget_default")
    original = _stage_checks(clean_postgres)
    (name,) = original
    _add_attempt(clean_postgres, "OCR")
    engine = create_engine(clean_postgres)
    with engine.begin() as connection:
        connection.execute(
            text(f'ALTER TABLE bridge_provider_attempts RENAME CONSTRAINT "{name}" TO odd_name')
        )
    engine.dispose()

    command.upgrade(config, "head")
    assert list(_stage_checks(clean_postgres)) == ["ck_bridge_provider_attempts_stage"]

    command.downgrade(config, "0021_unlimited_budget_default")
    assert _stage_checks(clean_postgres) == original
