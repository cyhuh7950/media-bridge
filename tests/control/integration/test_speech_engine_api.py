"""Register a speech engine in the console and hear a recording through it, as an operator does."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
import pytest
from starlette.testclient import TestClient

from media_bridge_control.api import build_control_app
from media_bridge_control.configuration import ConfigurationError, ConfigurationService
from media_bridge_control.models import ModelCapability, Policy
from media_bridge_control.schemas import ProviderCreate, ProviderUpdate
from media_bridge_control.secrets import GatewaySecretResolver
from tests.control.p2b_helpers import StubGatewayClient, configured_control, sample_password

SPOKEN = "다음 회의는 금요일 오후 세 시입니다."


@pytest.mark.parametrize("key", [None, "synthetic-speech-key"])
def test_registered_engine_hears_and_the_text_model_answers(
    migrated_postgres: str, monkeypatch: pytest.MonkeyPatch, key: str | None
) -> None:
    database, service = configured_control(migrated_postgres)
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "cleaner":
            return httpx.Response(
                200, content=b"fLaC clean", headers={"X-Audio-Milliseconds": "900"}
            )
        sent.append(request)
        if request.url.host == "stt.example":
            return httpx.Response(200, json={"text": SPOKEN})
        return httpx.Response(200, json={"choices": [{"message": {"content": "금요일 3시"}}]})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        "media_bridge_control.test_lab.httpx.AsyncClient",
        lambda **_options: real_client(transport=httpx.MockTransport(handler)),
    )
    client = TestClient(
        build_control_app(
            service=service,
            allowed_origin="https://control.test",
            allowed_host="control.test",
            gateway_client=StubGatewayClient(),
            secret_resolver=GatewaySecretResolver(),
            audio_cleaner_url="http://cleaner:8090",
        ),
        base_url="https://control.test",
    )
    login = client.post(
        "/admin/v1/auth/login",
        headers={"origin": "https://control.test"},
        json={"username": "admin", "password": sample_password()},
    )
    headers = {"origin": "https://control.test", "x-csrf-token": login.json()["csrf_token"]}

    def register(path: str, **body: Any) -> dict[str, Any]:
        response = client.post(f"/admin/v1/{path}", headers=headers, json=body)
        assert response.status_code == 201, response.text
        result: dict[str, Any] = response.json()
        return result

    database_key = {"kind": "db", "identifier": "provider_api_key"}
    speech = register(
        "providers",
        name="office-stt",
        kind="analysis",
        catalog_id="custom-speech-compatible",
        endpoint="https://stt.example/v1",
        secret_ref=database_key,
        **({} if key is None else {"api_key": key}),
    )
    assert speech["capabilities"] == ["audio"]
    assert speech["has_api_key"] is (key is not None)
    answerer = register(
        "providers",
        name="solar",
        kind="llm",
        catalog_id="upstage-solar",
        endpoint="https://solar.example/v1",
        secret_ref=database_key,
        api_key="synthetic-solar-key",
    )
    register(
        "routing-profiles",
        name="음성 질문",
        analysis_provider_ids=[speech["id"]],
        llm_provider_ids=[answerer["id"]],
    )
    payload = {
        "user_request": "회의는 언제야?",
        "media_type": "audio",
        "filename": "meeting.wav",
        "declared_mime": "audio/wav",
        "media_base64": base64.b64encode(b"RIFF0000WAVE synthetic").decode(),
    }

    response = client.post("/admin/v1/test-lab/preview", headers=headers, json=payload)

    assert response.status_code == 200, response.text
    assert response.json()["extractedText"] == SPOKEN
    assert response.json()["answer"] == "금요일 3시"
    to_speech, to_solar = sent
    assert to_speech.headers.get("authorization") == (None if key is None else f"Bearer {key}")
    question = json.loads(to_solar.content)["messages"][0]["content"]
    assert SPOKEN in question
    assert b"RIFF" not in to_solar.content

    picture = {**payload, "media_type": "image", "declared_mime": "image/png"}
    response = client.post("/admin/v1/test-lab/preview", headers=headers, json=picture)
    assert response.json() == {"error": {"code": "routing_provider_unavailable"}}
    assert len(sent) == 2
    database.close()


def test_editing_a_speech_engine(migrated_postgres: str) -> None:
    database, control = configured_control(migrated_postgres)
    service = ConfigurationService(database, control.security)
    created = service.create_provider(
        ProviderCreate.model_validate(
            {
                "name": "speech",
                "kind": "analysis",
                "catalog_id": "openai-speech",
                "model_id": "gpt-transcribe",
                "endpoint": "https://api.openai.com/v1",
                "secret_ref": {"kind": "db", "identifier": "provider_api_key"},
                "api_key": "synthetic-openai-key",
            }
        )
    )
    provider_id = UUID(created["id"])

    def edit(**changes: Any) -> dict[str, Any]:
        return service.update_provider(provider_id, ProviderUpdate.model_validate(changes))

    # Ordinary edits keep the key.
    assert edit(name="renamed")["has_api_key"] is True
    assert edit(endpoint="https://api.openai.com/v1/audio/transcriptions")["has_api_key"] is True
    with pytest.raises(ConfigurationError, match="speech_provider_invalid"):
        edit(catalog_id="upstage-document-parse")

    # One company's key must not follow the engine to another address.
    moved = edit(catalog_id="custom-speech-compatible", endpoint="https://stt.example/v1")
    assert moved["has_api_key"] is False
    assert moved["model_id"] is None
    assert edit(api_key="synthetic-office-key")["has_api_key"] is True
    assert edit(endpoint="https://other.example/v1")["has_api_key"] is False
    assert edit(endpoint="https://stt.example/v1", api_key="synthetic-new")["has_api_key"] is True
    database.close()


def test_longest_audio_is_set_kept_and_cleared(migrated_postgres: str) -> None:
    database, control = configured_control(migrated_postgres)
    service = ConfigurationService(database, control.security)
    created = service.create_provider(
        ProviderCreate.model_validate(
            {
                "name": "speech",
                "kind": "analysis",
                "catalog_id": "custom-speech-compatible",
                "endpoint": "https://stt.example/v1",
                "secret_ref": {"kind": "db", "identifier": "provider_api_key"},
                "max_audio_seconds": 60,
            }
        )
    )
    assert created["max_audio_seconds"] == 60
    # Nothing is published without a model and a policy.
    with database.session() as session:
        session.add(
            ModelCapability(
                model_id="text-model", input_modalities=["text"], reviewed_at=datetime.now(UTC)
            )
        )
        session.add(Policy(name="policy", body={}))

    def edit(**changes: Any) -> Any:
        return service.update_provider(
            UUID(created["id"]), ProviderUpdate.model_validate(changes)
        )["max_audio_seconds"]

    def published() -> Any:
        with database.session() as session:
            (provider,) = service._snapshot_body(session)["providers"]
        return provider["max_audio_seconds"]

    assert edit(name="renamed") == 60
    assert published() == 60
    assert service.list_providers()[0]["max_audio_seconds"] == 60
    assert edit(max_audio_seconds=90) == 90
    assert edit(max_audio_seconds=None) is None
    assert published() is None
    database.close()
