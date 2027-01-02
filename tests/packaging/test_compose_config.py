from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deploy"


def _compose() -> dict[str, object]:
    return yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))


def test_gateway_timeout_candidate_is_scoped_to_data_service() -> None:
    overlay = yaml.safe_load((DEPLOY / "compose.gateway-timeout.yaml").read_text(encoding="utf-8"))
    assert set(overlay["services"]) == {"media-bridge-data"}
    assert overlay["services"]["media-bridge-data"]["environment"] == {
        "MEDIA_BRIDGE_MODEL_READ_TIMEOUT_SECONDS": "${MEDIA_BRIDGE_MODEL_READ_TIMEOUT_SECONDS:-80}"
    }
    proxy = (DEPLOY / "nginx" / "media-bridge-gateway-timeout.conf").read_text(encoding="utf-8")
    directives = [
        line.strip() for line in proxy.splitlines() if line.strip() and not line.startswith("#")
    ]
    assert directives == ["proxy_read_timeout 115s;"]
    assert 80 < 115 < 120


def test_compose_has_four_isolated_services() -> None:
    config = _compose()
    services = config["services"]
    assert set(services) == {
        "media-bridge-db",
        "media-bridge-control",
        "media-bridge-data",
        "media-bridge-audio",
    }
    assert "ports" not in services["media-bridge-db"]
    assert config["networks"]["database"]["internal"] is True
    assert set(services["media-bridge-db"]["networks"]) == {"database"}
    assert set(services["media-bridge-data"]["networks"]) == {
        "database",
        "product",
        "egress",
        "audio",
    }
    assert set(services["media-bridge-control"]["networks"]) == {
        "database",
        "product",
        "egress",
        "audio",
    }


def test_audio_cleaner_has_no_secrets_storage_or_way_out() -> None:
    config = _compose()
    services = config["services"]
    audio = services["media-bridge-audio"]
    assert audio["networks"] == ["audio"]
    network = config["networks"]["audio"]
    assert network["internal"] is True
    gateway_mode = network["driver_opts"]["com.docker.network.bridge.gateway_mode_ipv4"]
    assert gateway_mode == "isolated"
    assert not {"secrets", "volumes", "ports", "env_file", "depends_on", "extra_hosts"} & set(audio)
    assert audio["image"].startswith("${MEDIA_BRIDGE_AUDIO_IMAGE:-")
    assert audio["mem_limit"]
    assert all(name.startswith("MEDIA_BRIDGE_AUDIO_") for name in audio["environment"])
    for name in ("media-bridge-control", "media-bridge-data"):
        service = services[name]
        assert (
            service["environment"]["MEDIA_BRIDGE_AUDIO_CLEANER_URL"]
            == "http://media-bridge-audio:8090"
        )
        # Pictures and text must keep working without it.
        assert "media-bridge-audio" not in service.get("depends_on", {})


def test_control_publishes_a_configurable_host_port() -> None:
    control = _compose()["services"]["media-bridge-control"]

    assert control["ports"] == [
        "${MEDIA_BRIDGE_CONTROL_BIND_ADDRESS:-127.0.0.1}"
        ":${MEDIA_BRIDGE_CONTROL_HOST_PORT:-18642}:8081"
    ]


def test_compose_applies_runtime_confinement() -> None:
    services = _compose()["services"]
    for name, service in services.items():
        assert service["read_only"] is True, name
        assert service["security_opt"] == ["no-new-privileges:true"], name
        assert service["cap_drop"] == ["ALL"], name
        assert service["pids_limit"] <= 256, name
        assert service["tmpfs"], name
        assert all(item.startswith("/") for item in service["tmpfs"]), name
        assert service["healthcheck"]["test"][0] == "CMD", name
    assert services["media-bridge-db"]["cap_add"] == [
        "CHOWN",
        "DAC_OVERRIDE",
        "FOWNER",
        "SETGID",
        "SETUID",
    ]
    assert "cap_add" not in services["media-bridge-control"]
    assert "cap_add" not in services["media-bridge-data"]
    assert "cap_add" not in services["media-bridge-audio"]


def test_snapshot_is_rw_for_control_and_ro_for_data() -> None:
    services = _compose()["services"]
    control_volumes = services["media-bridge-control"]["volumes"]
    assert "snapshots:/var/lib/media-bridge/snapshots" in control_volumes
    assert (
        "snapshots:/var/lib/media-bridge/snapshots:ro"
        in services["media-bridge-data"]["volumes"]
    )
    assert "media-bridge-control" not in services["media-bridge-data"].get("depends_on", {})


def test_compose_uses_secret_files_not_literal_values() -> None:
    config = _compose()
    for secret in config["secrets"].values():
        assert set(secret) == {"file"}
    serialized = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")
    assert "PASSWORD=" not in serialized
    assert "PRIVATE_KEY=" not in serialized
    assert ":latest" not in serialized


def test_provider_credentials_and_endpoints_are_database_managed() -> None:
    config = _compose()
    data = config["services"]["media-bridge-data"]
    environment = data["environment"]

    assert "MEDIA_BRIDGE_OCR_ENDPOINT" not in environment
    assert "MEDIA_BRIDGE_VISION_ENDPOINT" not in environment
    assert "MEDIA_BRIDGE_VISION_MODEL" not in environment
    assert not any(name.endswith("_API_KEY_FILE") for name in environment)
    assert not {"ocr_api_key", "vision_api_key", "solar_api_key"} & set(config["secrets"])
    assert not {"ocr_api_key", "vision_api_key", "solar_api_key"} & set(data["secrets"])


def test_default_downstream_endpoint_satisfies_gateway_transport_policy() -> None:
    data = _compose()["services"]["media-bridge-data"]
    endpoint = data["environment"]["MEDIA_BRIDGE_DOWNSTREAM_RESPONSES_URL"]

    assert "http://host.docker.internal" not in endpoint
    assert "https://localhost/v1/responses" in endpoint


def test_control_and_gateway_credential_digest_use_the_same_pepper_source() -> None:
    secrets = _compose()["secrets"]

    assert secrets["control_security_pepper"]["file"].endswith(
        "./secrets/control-security-pepper.secret}"
    )
    assert secrets["gateway_auth_pepper"]["file"].endswith(
        "./secrets/control-security-pepper.secret}"
    )


def test_control_migrates_from_secret_file_before_start() -> None:
    control = _compose()["services"]["media-bridge-control"]
    assert control["command"] == [
        "python",
        "/opt/media-bridge/deploy/scripts/migrate.py",
        "--database-url-file",
        "/run/secrets/control_database_url",
        "--alembic-ini",
        "/opt/media-bridge/migrations/alembic.ini",
        "--apply",
        "--start-control",
    ]


def test_test_override_only_publishes_loopback_ports() -> None:
    source = (DEPLOY / "compose.test.yaml").read_text(encoding="utf-8")
    assert "127.0.0.1:${MEDIA_BRIDGE_TEST_CONTROL_PORT:-18081}:8081" in source
    assert "127.0.0.1:${MEDIA_BRIDGE_TEST_DATA_PORT:-18001}:8001" in source
    assert "0.0.0.0:" not in source
