from __future__ import annotations

import asyncio
import base64
import os
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from media_bridge.backends import AnthropicVisionBackend
from media_bridge.config_snapshot import SignedSnapshot, SnapshotVerificationError
from media_bridge_control.configuration import ConfigurationService
from media_bridge_control.models import Provider
from media_bridge_control.snapshots import SnapshotSigner
from media_bridge_gateway.entrypoints import (
    GatewayConfigurationError,
    build_gateway_process_from_environment,
    run_gateway,
)
from media_bridge_gateway.runtime import _snapshot_analysis_profile
from tests.control.snapshot_helpers import private_key_pem, snapshot_body


def _install_valid_gateway_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    speech: dict[str, Any] | None = None,
) -> Path:
    signer = SnapshotSigner(key_id="gateway-key", private_key_pem=private_key_pem())
    body = snapshot_body()
    llm_provider_id = "00000000-0000-0000-0000-000000000099"
    body["providers"].append(
        {
            "id": llm_provider_id,
            "kind": "llm",
            "enabled": True,
            "catalog_id": "upstage-solar",
            "protocol": "openai-chat-completions",
            "endpoint": "https://api.upstage.ai/v1/chat/completions",
            "model_id": "solar-pro4",
            "reasoning_effort": "high",
        }
    )
    body["registry"]["models"][0]["provider_id"] = llm_provider_id
    if speech is not None:
        body["providers"].append(speech)
        body["routing_profiles"] = [
            {"id": "route", "enabled": True, "analysis_provider_ids": [speech["id"]]}
        ]
    body["registry"]["models"][0]["aliases"] = ["public/text-alias"]
    snapshot = signer.sign(
        snapshot_id=UUID("00000000-0000-0000-0000-000000000001"),
        version=1,
        issued_at=datetime(2026, 8, 24, 8, 0, tzinfo=UTC),
        body=body,
    )
    snapshot_path = tmp_path / "active-snapshot.json"
    snapshot_path.write_text(snapshot.model_dump_json())
    public_key = base64.urlsafe_b64encode(signer.public_key_bytes).rstrip(b"=").decode()
    settings = {
        "MEDIA_BRIDGE_SNAPSHOT_KEY_ID": "gateway-key",
        "MEDIA_BRIDGE_SNAPSHOT_PUBLIC_KEY": public_key,
        "MEDIA_BRIDGE_SNAPSHOT_PATH": str(snapshot_path),
        "MEDIA_BRIDGE_ASSET_ROOT": str(tmp_path / "assets"),
        "MEDIA_BRIDGE_GATEWAY_AUTH_PEPPER": "p" * 32,
        "MEDIA_BRIDGE_RECEIPT_SECRET": "r" * 32,
        "MEDIA_BRIDGE_OCR_ENDPOINT": "https://provider.test/v1/ocr",
        "MEDIA_BRIDGE_OCR_API_KEY": "ocr-test-value",
        "MEDIA_BRIDGE_VISION_ENDPOINT": "https://provider.test/v1/responses",
        "MEDIA_BRIDGE_VISION_MODEL": "vision-model",
        "MEDIA_BRIDGE_VISION_API_KEY": "vision-test-value",
        "MEDIA_BRIDGE_DOWNSTREAM_RESPONSES_URL": (
            "http://127.0.0.1:20128/v1/responses"
        ),
        "MEDIA_BRIDGE_DOWNSTREAM_API_KEY": "downstream-test-value",
        "MEDIA_BRIDGE_CONTROL_DATABASE_URL": "postgresql+psycopg://test:test@localhost/test",
    }
    for name, value in settings.items():
        monkeypatch.setenv(name, value)

    class FakeSession:
        def __init__(self) -> None:
            self.provider_id_reads: list[object] = []

        def scalars(self, _statement: Any) -> list[object]:
            capability = os.environ["TEST_DB_ONLY_ANALYSIS"]
            return [SimpleNamespace(id="only", capabilities=[capability])]

        def scalar(self, statement: Any) -> object:
            if "TEST_DB_ONLY_ANALYSIS" in os.environ:
                return None
            providers = [
                SimpleNamespace(
                    id="00000000-0000-0000-0000-000000000001",
                    catalog_id="upstage-document-parse",
                    endpoint=os.environ.get(
                        "TEST_DB_OCR_ENDPOINT", "https://provider.test/v1/ocr"
                    ),
                    model_id="document-parse",
                    enabled=True,
                    encrypted_api_key="encrypted-ocr",
                ),
                SimpleNamespace(
                    id="00000000-0000-0000-0000-000000000003",
                    catalog_id=os.environ.get("TEST_DB_VISION_CATALOG", "openai-vision"),
                    endpoint="https://vision-from-db.test/v1/chat/completions",
                    model_id="vision-model-from-db",
                    enabled=True,
                    encrypted_api_key="encrypted-vision",
                ),
                SimpleNamespace(
                    id="00000000-0000-0000-0000-000000000002",
                    catalog_id="upstage-solar",
                    endpoint="https://api.upstage.ai/v1",
                    model_id="solar-pro4",
                    enabled=True,
                    encrypted_api_key="encrypted-solar",
                ),
            ]
            wanted = statement.compile().params.values()
            return next((item for item in providers if item.catalog_id in wanted), None)

        def get(self, _model: object, provider_id: object) -> object:
            self.provider_id_reads.append(provider_id)
            return SimpleNamespace(
                id=provider_id,
                enabled=True,
                catalog_id=os.environ.get("TEST_DB_VISION_CATALOG", "openai-vision"),
                endpoint=os.environ.get(
                    "TEST_DB_CURRENT_ENDPOINT", "https://vision-from-db.test/v1/chat/completions"
                ),
                encrypted_api_key="encrypted-provider",
            )

    class FakeDatabase:
        def __init__(self, _url: str) -> None:
            self.session_value = FakeSession()

        @contextmanager
        def session(self) -> Any:
            yield self.session_value

        def close(self) -> None:
            return None

    monkeypatch.setattr("media_bridge_gateway.entrypoints.Database", FakeDatabase)
    monkeypatch.setattr(
        "media_bridge_gateway.entrypoints.SecurityContext.decrypt_secret",
        lambda _self, _value: "db-decrypted-key",
    )
    return snapshot_path


def _track_async_clients(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    clients: list[Any] = []

    class TrackingAsyncClient:
        def __init__(self, **kwargs: object) -> None:
            self.closed = False
            self.kwargs = kwargs
            clients.append(self)

        async def aclose(self) -> None:
            self.closed = True

    monkeypatch.setattr(
        "media_bridge_gateway.entrypoints.httpx.AsyncClient",
        TrackingAsyncClient,
    )
    return clients


def test_gateway_backend_client_uses_explicit_ca_without_trusting_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    ca_file = tmp_path / "staging-ca.pem"
    ca_file.write_text("test-ca")
    monkeypatch.setenv("MEDIA_BRIDGE_BACKEND_CA_FILE", str(ca_file))
    clients = _track_async_clients(monkeypatch)

    process = build_gateway_process_from_environment()

    assert len(clients) == 1
    assert clients[0].kwargs["verify"] == str(ca_file)
    assert all(client.kwargs["trust_env"] is False for client in clients)
    asyncio.run(process.close())


def test_gateway_console_entrypoint_is_callable() -> None:
    assert callable(run_gateway)


def test_gateway_process_factory_builds_from_strict_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)

    process = build_gateway_process_from_environment()

    assert process.runtime.current().version == 1
    assert process.runtime.current().models == ("vendor/text-model",)
    assert process.runtime.current().gate.resolve_capability(
        "public/text-alias"
    ).state.value == "non_vision"
    downstream = process.runtime.current().downstream
    assert downstream._provider_for_target("vendor/text-model")["id"] == (
        "00000000-0000-0000-0000-000000000099"
    )
    provider = downstream._provider_for_target("vendor/text-model")
    backend = downstream._backend_factory(provider)
    assert backend._credential_loader() == "db-decrypted-key"
    assert process.database.session_value.provider_id_reads == [
        UUID("00000000-0000-0000-0000-000000000099")
    ]
    assert downstream._provider_for_target("public/text-alias")["id"] == provider["id"]
    asyncio.run(process.close())
    assert list((tmp_path / "assets").iterdir()) == []


@pytest.mark.parametrize(("value", "expected"), [(None, 4), ("1", 1), ("16", 16)])
def test_number_of_parallel_conversions_is_a_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str | None, expected: int
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    if value is not None:
        monkeypatch.setenv("MEDIA_BRIDGE_PARALLEL_MEDIA", value)

    process = build_gateway_process_from_environment()

    assert process.runtime.current().gate.parallel_media == expected
    asyncio.run(process.close())


@pytest.mark.parametrize("value", ["0", "17", "many"])
def test_unusable_number_of_parallel_conversions_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    monkeypatch.setenv("MEDIA_BRIDGE_PARALLEL_MEDIA", value)

    with pytest.raises(GatewayConfigurationError, match="MEDIA_BRIDGE_PARALLEL_MEDIA"):
        build_gateway_process_from_environment()


def test_vision_provider_details_come_from_database_not_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    monkeypatch.delenv("MEDIA_BRIDGE_VISION_ENDPOINT")
    monkeypatch.delenv("MEDIA_BRIDGE_VISION_MODEL")

    process = build_gateway_process_from_environment()

    vision = process.runtime.current().gate._vision_backend
    assert vision._backend._endpoint == "https://vision-from-db.test/v1/chat/completions"
    assert vision._backend._model == "vision-model-from-db"
    asyncio.run(process.close())


def test_anthropic_vision_provider_is_used_when_registered(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    monkeypatch.setenv("TEST_DB_VISION_CATALOG", "anthropic-vision")

    process = build_gateway_process_from_environment()

    vision = process.runtime.current().gate._vision_backend
    assert type(vision._backend) is AnthropicVisionBackend
    assert vision._backend._model == "vision-model-from-db"
    assert vision._backend._credential_loader() == "db-decrypted-key"
    asyncio.run(process.close())


def test_vision_key_is_withheld_after_the_provider_is_changed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    process = build_gateway_process_from_environment()
    loader = process.runtime.current().gate._vision_backend._backend._credential_loader
    assert loader() == "db-decrypted-key"

    monkeypatch.setenv("TEST_DB_CURRENT_ENDPOINT", "https://another-company.test/v1/messages")

    with pytest.raises(ValueError, match="restart"):
        loader()
    asyncio.run(process.close())


def _speech_row(**changes: Any) -> Provider:
    values: dict[str, Any] = {
        "id": UUID("00000000-0000-0000-0000-000000000077"),
        "name": "office-stt",
        "kind": "analysis",
        "catalog_id": "custom-speech-compatible",
        "endpoint": "https://stt.test/v1",
        "protocol": "openai-audio-transcriptions",
        "capabilities": ["audio"],
        "secret_ref_kind": "db",
        "secret_ref_identifier": "provider_api_key",
        "encrypted_api_key": None,
        "enabled": True,
    }
    return Provider(**{**values, **changes})


@pytest.mark.parametrize(
    ("published", "stored", "expected"),
    [
        ({}, {}, None),
        ({"encrypted_api_key": "sealed"}, {"encrypted_api_key": "sealed"}, "db-decrypted-key"),
        ({}, {"enabled": False}, ValueError),
        ({}, {"endpoint": "https://elsewhere.test/v1"}, ValueError),
        ({}, {"model_id": "other"}, ValueError),
        ({}, {"protocol": "deepgram-listen"}, ValueError),
        ({}, {"encrypted_api_key": "sealed"}, ValueError),
        ({"encrypted_api_key": "sealed"}, {}, ValueError),
        ({"secret_ref_kind": "env"}, {"secret_ref_kind": "env"}, ValueError),
    ],
    ids=["no-key", "key", "turned-off", "moved", "other-model", "other-protocol", "key-added",
         "key-removed", "key-elsewhere"],
)
def test_speech_engine_must_match_what_was_published(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    published: dict[str, Any], stored: dict[str, Any], expected: Any,
) -> None:
    speech = ConfigurationService._provider(_speech_row(**published))
    _install_valid_gateway_environment(tmp_path, monkeypatch, speech=speech)
    process = build_gateway_process_from_environment()
    session = process.database.session_value
    monkeypatch.setattr(session, "get", lambda *_args: _speech_row(**stored))

    engine = process.runtime.current().gate._speech_engine_for("vendor/text-model")
    loader = engine._backend._backend._credential_loader
    if expected is ValueError:
        with pytest.raises(ValueError, match="provider"):
            loader()
    else:
        assert loader() == expected
    asyncio.run(process.close())


def test_speech_settings_reach_the_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    speech = ConfigurationService._provider(_speech_row())
    _install_valid_gateway_environment(tmp_path, monkeypatch, speech=speech)
    monkeypatch.setenv("MEDIA_BRIDGE_AUDIO_CLEANER_URL", "http://cleaner:8090")
    monkeypatch.setenv("MEDIA_BRIDGE_SPEECH_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("MEDIA_BRIDGE_TRANSCRIPT_REUSE_SECONDS", "45")
    process = build_gateway_process_from_environment()

    gate = process.runtime.current().gate
    engine = gate._speech_engine_for("vendor/text-model")
    assert engine._cleaner._url == "http://cleaner:8090/clean"
    assert (engine._timeout, engine._cache._ttl) == (12, 45)
    # A publication replaces the gate; what was heard before stays usable.
    published = Path(os.environ["MEDIA_BRIDGE_SNAPSHOT_PATH"]).read_text(encoding="utf-8")
    snapshot = SignedSnapshot.model_validate_json(published)
    renewed = process.runtime._generation_factory.build(snapshot).gate
    assert renewed is not gate
    assert renewed._speech_engine_for("vendor/text-model")._cache is engine._cache
    asyncio.run(process.close())


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MEDIA_BRIDGE_AUDIO_CLEANER_URL", "ftp://cleaner"),
        ("MEDIA_BRIDGE_AUDIO_CLEANER_URL", "http://user:word@cleaner"),
        ("MEDIA_BRIDGE_SPEECH_TIMEOUT_SECONDS", "0"),
        ("MEDIA_BRIDGE_TRANSCRIPT_REUSE_SECONDS", "-1"),
    ],
)
def test_unusable_speech_setting_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    monkeypatch.setenv(name, value)
    with pytest.raises(GatewayConfigurationError, match=name):
        build_gateway_process_from_environment()


@pytest.mark.parametrize(
    ("routed", "running", "profile"),
    [
        ("openai-vision", "openai-vision", "generic"),
        ("anthropic-vision", "anthropic-vision", "generic"),
        ("anthropic-vision", "openai-vision", None),
        ("openai-vision", None, None),
        (None, "anthropic-vision", "document"),
    ],
)
def test_images_only_go_to_the_routed_vision_provider(
    routed: str | None, running: str | None, profile: str | None
) -> None:
    providers = [{"id": "ocr", "catalog_id": "upstage-document-parse", "enabled": True}]
    if routed:
        providers.append({"id": "vision", "catalog_id": routed, "enabled": True})
    snapshot: Any = SimpleNamespace(
        body={
            "providers": providers,
            "routing_profiles": [
                {"enabled": True, "analysis_provider_ids": [item["id"] for item in providers]}
            ],
        }
    )

    assert _snapshot_analysis_profile(snapshot, running) == profile


@pytest.mark.parametrize("catalog_id", ["custom-speech-compatible", None])
@pytest.mark.parametrize("separate_route", [False, True])
def test_speech_engine_does_not_change_how_images_are_handled(
    catalog_id: str | None, separate_route: bool
) -> None:
    snapshot: Any = SimpleNamespace(
        body={
            "providers": [
                {"id": "ocr", "catalog_id": "upstage-document-parse", "enabled": True},
                {
                    "id": "speech",
                    "catalog_id": catalog_id,
                    "enabled": True,
                    "capabilities": ["audio"],
                },
            ],
            "routing_profiles": [
                {"enabled": True, "analysis_provider_ids": ids}
                for ids in ([["ocr"], ["speech"]] if separate_route else [["speech", "ocr"]])
            ],
        }
    )

    assert _snapshot_analysis_profile(snapshot, None) == "document"


def test_speech_engine_is_not_mistaken_for_a_document_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    monkeypatch.setenv("TEST_DB_ONLY_ANALYSIS", "audio")

    with pytest.raises(GatewayConfigurationError, match="analysis Provider"):
        build_gateway_process_from_environment()


def test_invalid_gateway_port_fails_before_process_resources_are_built(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MEDIA_BRIDGE_GATEWAY_PORT", "0")

    with pytest.raises(GatewayConfigurationError, match="allowed range"):
        run_gateway()


def test_invalid_backend_endpoint_closes_partial_clients(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    monkeypatch.setenv("TEST_DB_OCR_ENDPOINT", "http://provider.test/v1/ocr")
    clients = _track_async_clients(monkeypatch)

    with pytest.raises(ValueError, match="credential-free HTTPS"):
        build_gateway_process_from_environment()

    assert clients
    assert all(client.closed is True for client in clients)


def test_tampered_snapshot_closes_partial_clients(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot_path = _install_valid_gateway_environment(tmp_path, monkeypatch)
    snapshot_path.write_text("{}")
    clients = _track_async_clients(monkeypatch)

    with pytest.raises(SnapshotVerificationError, match="snapshot"):
        build_gateway_process_from_environment()

    assert len(clients) == 1
    assert all(client.closed is True for client in clients)


def test_app_build_failure_closes_partial_clients(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_valid_gateway_environment(tmp_path, monkeypatch)
    clients = _track_async_clients(monkeypatch)

    def fail_app_build(**_kwargs: object) -> object:
        raise RuntimeError("simulated app build failure")

    monkeypatch.setattr(
        "media_bridge_gateway.entrypoints.build_gateway_app",
        fail_app_build,
    )

    with pytest.raises(RuntimeError, match="app build failure"):
        build_gateway_process_from_environment()

    assert len(clients) == 1
    assert all(client.closed is True for client in clients)
