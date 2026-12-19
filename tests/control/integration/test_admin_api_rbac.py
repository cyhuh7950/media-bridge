from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from starlette.testclient import TestClient

from media_bridge_control.api import build_control_app
from media_bridge_control.bootstrap import ControlPlaneService
from media_bridge_control.db import Database
from media_bridge_control.models import Provider, User
from media_bridge_control.security import SecurityContext


def _value() -> str:
    return "correct horse battery staple"


def _reference_name() -> str:
    return "MEDIA_BRIDGE_TEST_API_KEY"


def _setup(database_url: str) -> tuple[ControlPlaneService, Database, object]:
    database = Database(database_url)
    security = SecurityContext(pepper=b"r" * 32)
    service = ControlPlaneService(
        database=database,
        security=security,
        now=lambda: datetime(2026, 8, 24, 2, 0, tzinfo=UTC),
    )
    token = service.issue_bootstrap_token()
    service.complete_bootstrap(token=token, username="admin", password=_value())
    with database.session() as session:
        session.add_all(
            [
                User(
                    username="operator",
                    password_hash=security.passwords.hash(_value()),
                    role="operator",
                    is_active=True,
                ),
                User(
                    username="viewer",
                    password_hash=security.passwords.hash(_value()),
                    role="viewer",
                    is_active=True,
                ),
            ]
        )
    app = build_control_app(
        service=service,
        allowed_origin="https://control.test",
        allowed_host="control.test",
    )
    return service, database, app


def _login(app: object, username: str) -> tuple[TestClient, str]:
    client = TestClient(app, base_url="https://control.test")
    response = client.post(
        "/admin/v1/auth/login",
        headers={"origin": "https://control.test"},
        json={"username": username, "password": _value()},
    )
    assert response.status_code == 200
    return client, response.json()["csrf_token"]


def _provider_payload(name: str) -> dict[str, object]:
    return {
        "name": name,
        "kind": "ocr",
        "endpoint": "https://provider.test/v1/ocr",
        "secret_ref": {"kind": "env", "identifier": _reference_name()},
        "enabled": True,
    }


def test_roles_are_enforced_by_admin_api(migrated_postgres: str) -> None:
    _, database, app = _setup(migrated_postgres)
    admin, admin_csrf = _login(app, "admin")
    operator, operator_csrf = _login(app, "operator")
    viewer, viewer_csrf = _login(app, "viewer")

    assert admin.get("/admin/v1/users").status_code == 200
    assert operator.get("/admin/v1/users").status_code == 403
    assert viewer.get("/admin/v1/users").status_code == 403
    assert admin.get("/admin/v1/providers").status_code == 200
    assert operator.get("/admin/v1/providers").status_code == 200
    assert viewer.get("/admin/v1/providers").status_code == 200
    for client in (admin, operator, viewer):
        response = client.get("/admin/v1/accounting/events")
        assert response.status_code == 200
        assert response.json() == []
    assert TestClient(app, base_url="https://control.test").get(
        "/admin/v1/accounting/events"
    ).status_code == 401

    created_provider_id = ""
    for client, csrf, name, expected in [
        (admin, admin_csrf, "admin-provider", 201),
        (operator, operator_csrf, "operator-provider", 201),
        (viewer, viewer_csrf, "viewer-provider", 403),
    ]:
        response = client.post(
            "/admin/v1/providers",
            headers={"origin": "https://control.test", "x-csrf-token": csrf},
            json=_provider_payload(name),
        )
        assert response.status_code == expected
        if name == "operator-provider":
            created_provider_id = response.json()["id"]

    forbidden_patch = viewer.patch(
        f"/admin/v1/providers/{created_provider_id}",
        headers={"origin": "https://control.test", "x-csrf-token": viewer_csrf},
        json={"enabled": False},
    )
    assert forbidden_patch.status_code == 403
    forbidden_delete = viewer.delete(
        f"/admin/v1/providers/{created_provider_id}",
        headers={"origin": "https://control.test", "x-csrf-token": viewer_csrf},
    )
    assert forbidden_delete.status_code == 403
    allowed_patch = operator.patch(
        f"/admin/v1/providers/{created_provider_id}",
        headers={"origin": "https://control.test", "x-csrf-token": operator_csrf},
        json={"enabled": False},
    )
    assert allowed_patch.status_code == 200
    forbidden_secret_change = operator.patch(
        f"/admin/v1/providers/{created_provider_id}",
        headers={"origin": "https://control.test", "x-csrf-token": operator_csrf},
        json={
            "secret_ref": {
                "kind": "external",
                "identifier": "vault://media-bridge/provider-key",
            }
        },
    )
    assert forbidden_secret_change.status_code == 403
    allowed_secret_change = admin.patch(
        f"/admin/v1/providers/{created_provider_id}",
        headers={"origin": "https://control.test", "x-csrf-token": admin_csrf},
        json={
            "secret_ref": {
                "kind": "external",
                "identifier": "vault://media-bridge/provider-key",
            }
        },
    )
    assert allowed_secret_change.status_code == 200
    database.close()


def test_only_admin_can_create_users(migrated_postgres: str) -> None:
    _, database, app = _setup(migrated_postgres)
    admin, admin_csrf = _login(app, "admin")
    operator, operator_csrf = _login(app, "operator")
    payload = {
        "username": "new-viewer",
        "password": _value(),
        "role": "viewer",
    }

    forbidden = operator.post(
        "/admin/v1/users",
        headers={"origin": "https://control.test", "x-csrf-token": operator_csrf},
        json=payload,
    )
    assert forbidden.status_code == 403
    created = admin.post(
        "/admin/v1/users",
        headers={"origin": "https://control.test", "x-csrf-token": admin_csrf},
        json=payload,
    )
    assert created.status_code == 201
    assert created.json()["role"] == "viewer"
    assert "password" not in created.text

    users = admin.get("/admin/v1/users").json()
    admin_id = next(item["id"] for item in users if item["username"] == "admin")
    new_viewer_id = next(
        item["id"] for item in users if item["username"] == "new-viewer"
    )
    forbidden_update = operator.patch(
        f"/admin/v1/users/{new_viewer_id}",
        headers={"origin": "https://control.test", "x-csrf-token": operator_csrf},
        json={"role": "operator"},
    )
    assert forbidden_update.status_code == 403
    updated = admin.patch(
        f"/admin/v1/users/{new_viewer_id}",
        headers={"origin": "https://control.test", "x-csrf-token": admin_csrf},
        json={"role": "operator", "is_active": True},
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "operator"
    last_admin = admin.patch(
        f"/admin/v1/users/{admin_id}",
        headers={"origin": "https://control.test", "x-csrf-token": admin_csrf},
        json={"role": "viewer"},
    )
    assert last_admin.status_code == 409
    assert last_admin.json() == {"error": {"code": "last_admin_required"}}
    database.close()


def test_provider_api_encrypts_raw_secret_and_persists_reference_only(
    migrated_postgres: str,
) -> None:
    _, database, app = _setup(migrated_postgres)
    operator, csrf = _login(app, "operator")

    raw_value = "sk-test-raw-value-never-store"
    created_with_key = operator.post(
        "/admin/v1/providers",
        headers={"origin": "https://control.test", "x-csrf-token": csrf},
        json={**_provider_payload("bad"), "api_key": raw_value},
    )
    assert created_with_key.status_code == 201
    assert created_with_key.json()["has_api_key"] is True
    assert raw_value not in created_with_key.text
    created = operator.post(
        "/admin/v1/providers",
        headers={"origin": "https://control.test", "x-csrf-token": csrf},
        json=_provider_payload("good"),
    )
    assert created.status_code == 201
    assert raw_value not in created.text

    with database.session() as session:
        provider = session.scalar(select(Provider).where(Provider.name == "bad"))
        assert provider is not None
        assert provider.encrypted_api_key is not None
        assert raw_value not in provider.encrypted_api_key
        persisted = " ".join(
            [
                provider.name,
                provider.endpoint,
                provider.secret_ref_kind,
                provider.secret_ref_identifier,
            ]
        )
        assert raw_value not in persisted
        assert provider.secret_ref_kind == "db"  # noqa: S105
        assert provider.secret_ref_identifier == "provider_api_key"  # noqa: S105
    database.close()
