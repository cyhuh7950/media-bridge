from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from media_bridge import preparation_v2
from media_bridge.contracts_v2 import InteropV2Request, InteropV2Result
from media_bridge.gate import caller_gone
from media_bridge.mcp_v2_server import schema_digest
from media_bridge.preparation_v2 import V2Preparer, V2Settings, v2_settings_from_environment
from media_bridge.workspace import CleanupError, TemporaryMediaWorkspace
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from tests.gateway.helpers import FakeOcr, FakeVision, build_test_runtime, png_bytes
from tests.gateway.integration.test_mcp_v2 import BASE_URL, rpc

PNG = png_bytes()
PNG_BASE64 = base64.b64encode(PNG).decode()
PNG_DIGEST = "sha256:" + hashlib.sha256(PNG).hexdigest()
SETTINGS = V2Settings("KR", "INTERNAL")


def v2_request(
    *,
    messages: list[dict[str, Any]] | None = None,
    policy: dict[str, Any] | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    now = datetime.now(UTC)
    request: dict[str, Any] = {
        "contract_version": "media-bridge-interop/v2",
        "request_id": "request-1",
        "trace_id": "trace-1",
        "idempotency_key": "key-1",
        "mode": "eoul",
        "canonical_messages": messages or [{"role": "user", "content": "￼"}],
        "assets": [
            {"inline_base64": PNG_BASE64, "digest": PNG_DIGEST, "media_type_hint": "image"}
        ],
        "target": {
            "model_id": "text-model",
            "capability_snapshot_version": "1",
            "capability_snapshot_digest": "sha256:" + "a" * 64,
            "capabilities": {"vision": False},
            "observed_at": now.isoformat(),
            "fresh_until": (now + timedelta(minutes=5)).isoformat(),
        },
        "transformation_policy": {
            "allowed_output_modalities": ["text"],
            "backend_allowlist": ["media-bridge"],
            "security_grade": "INTERNAL",
            "region": "KR",
            "max_asset_bytes": 1_000_000,
            "max_assets": 4,
            "ttl_seconds": 60,
            **(policy or {}),
        },
        "original_retention": "delete_after_transform",
        "hop": {"hop_id": "trace-1", "visited_gateways": [], "max_hops": 2},
    }
    request.update(overrides)
    return request


def call_prepare(
    tmp_path: Path,
    request: dict[str, Any],
    *,
    ocr: Any = None,
    vision: Any = None,
    settings: V2Settings = SETTINGS,
    workspace_factory: Any = None,
    analysis_route: bool = False,
) -> dict[str, Any]:
    runtime, _downstream, asset_store = build_test_runtime(
        tmp_path,
        ocr=ocr,
        vision=vision,
        workspace_factory=workspace_factory,
        analysis_route=analysis_route,
    )
    app = build_gateway_app(
        runtime=runtime,
        asset_store=asset_store,
        rate_limiter=CredentialRouteRateLimiter(
            capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
        ),
        v2_settings=settings,
    )
    with TestClient(app, base_url=BASE_URL) as client:
        response = rpc(
            client, "/mcp/v2", "tools/call", {"name": "prepare_for_model", "arguments": request}
        )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    assert not result.get("isError"), result
    return result["structuredContent"]


def test_prepares_inline_png_with_evidence(tmp_path: Path) -> None:
    result = call_prepare(tmp_path, v2_request())

    assert result["status"] == "PREPARED" and result["original_media_removed"] is True
    assert result["information_loss"] == {
        "present": True,
        "categories": ["image_to_text"],
        "summary": "",
    }
    assert result["required_capabilities_after"] == {"input_modalities": ["text"]}
    assert result["confidence"] is None and result["warnings"] == ["confidence_unmeasured"]
    assert result["backend"]["id"] == "media-bridge"
    assert result["asset_digests"] == [PNG_DIGEST]
    assert [t["kind"] for t in result["transformations"]] == ["ocr", "vision"]
    assert {t["backend"] for t in result["transformations"]} == {"media-bridge"}
    assert {t["input_digest"] for t in result["transformations"]} == {PNG_DIGEST}
    assert [(p["stage"], p["evidence_digest"]) for p in result["provenance"]] == [
        (t["kind"], t["output_digest"]) for t in result["transformations"]
    ]
    assert result["prepared_marker"]["schema_digest"] == "sha256:" + schema_digest()
    text = result["sanitized_messages"][-1]["content"]
    assert "ERROR 104" in text and "red terminal" in text and "￼" not in text
    assert PNG_BASE64 not in json.dumps(result)
    assert result["token_estimate"] == {
        "input": len(text.encode()),
        "method": "utf8_bytes_upper_bound",
    }


def test_selected_document_parse_profile_does_not_require_vision(tmp_path: Path) -> None:
    result = call_prepare(tmp_path, v2_request(), analysis_route=True)
    assert result["status"] == "PREPARED" and result["original_media_removed"] is True
    assert [t["kind"] for t in result["transformations"]] == ["ocr"]
    assert "ERROR 104" in result["sanitized_messages"][-1]["content"]
    assert "red terminal" not in result["sanitized_messages"][-1]["content"]


def test_keeps_original_text_and_earlier_messages(tmp_path: Path) -> None:
    messages = [
        {"role": "system", "content": "Be brief"},
        {"role": "user", "content": "Earlier"},
        {"role": "assistant", "content": "Ok"},
        {"role": "user", "content": "Diagnose"},
    ]
    result = call_prepare(tmp_path, v2_request(messages=messages))

    assert result["sanitized_messages"][:3] == messages[:3]
    assert result["sanitized_messages"][3]["content"].startswith("Diagnose")
    assert "ERROR 104" in result["sanitized_messages"][3]["content"]


def asset(**changes: Any) -> dict[str, Any]:
    value = {"inline_base64": PNG_BASE64, "digest": PNG_DIGEST, "media_type_hint": "image"}
    value.update(changes)
    return {key: item for key, item in value.items() if item is not None}


TEXT = b"not an image"
NOW = datetime.now(UTC)
STALE_TARGET = {
    "model_id": "text-model",
    "capability_snapshot_version": "1",
    "capability_snapshot_digest": "sha256:" + "a" * 64,
    "capabilities": {"vision": False},
    "observed_at": (NOW - timedelta(minutes=10)).isoformat(),
    "fresh_until": (NOW - timedelta(minutes=5)).isoformat(),
}


@pytest.mark.parametrize(
    ("request_changes", "settings", "code"),
    [
        ({}, V2Settings(None, None), "POLICY_DENIED"),
        ({"policy": {"region": "US"}}, SETTINGS, "POLICY_DENIED"),
        ({"policy": {"security_grade": "RESTRICTED"}}, SETTINGS, "POLICY_DENIED"),
        ({"policy": {"security_grade": "standard"}}, SETTINGS, "POLICY_DENIED"),
        ({"policy": {"allowed_output_modalities": ["image"]}}, SETTINGS, "POLICY_DENIED"),
        ({"policy": {"profile": "other"}}, SETTINGS, "POLICY_DENIED"),
        ({"policy": {"backend_allowlist": ["other"]}}, SETTINGS, "POLICY_DENIED"),
        ({"policy": {"max_assets": 1}, "assets": [asset(), asset()]}, SETTINGS,
         "SIZE_LIMIT_EXCEEDED"),
        ({"assets": [{"signed_url": "https://example.test/a.png", "digest": PNG_DIGEST}]},
         SETTINGS, "MEDIA_UNSUPPORTED"),
        ({"assets": [asset(inline_base64=base64.b64encode(TEXT).decode(),
                           digest="sha256:" + hashlib.sha256(TEXT).hexdigest())]},
         SETTINGS, "MEDIA_UNSUPPORTED"),
        ({"assets": [asset(digest="sha256:" + "0" * 64)]}, SETTINGS, "MEDIA_UNSUPPORTED"),
        ({"assets": [asset(digest=None)]}, SETTINGS, "MEDIA_UNSUPPORTED"),
        ({"messages": [{"role": "assistant", "content": "x"}]}, SETTINGS, "MEDIA_UNSUPPORTED"),
        ({"policy": {"max_asset_bytes": 8}}, SETTINGS, "SIZE_LIMIT_EXCEEDED"),
        ({"messages": [{"role": "user", "content": [{"type": "image"}]},
                       {"role": "user", "content": "x"}]}, SETTINGS, "MEDIA_UNSUPPORTED"),
        ({"target": STALE_TARGET}, SETTINGS, "CAPABILITY_STALE"),
        ({"target": STALE_TARGET, "mode": "standalone"}, SETTINGS, "CAPABILITY_STALE"),
        ({"target": {**STALE_TARGET, "capabilities": {"vision": "unknown"}}}, SETTINGS,
         "CAPABILITY_UNKNOWN"),
    ],
)
def test_blocks_before_any_backend_call(
    tmp_path: Path, request_changes: dict[str, Any], settings: V2Settings, code: str
) -> None:
    ocr = FakeOcr()
    result = call_prepare(tmp_path, v2_request(**request_changes), ocr=ocr, settings=settings)

    assert result["status"] == "BLOCKED"
    assert result["error"]["code"] == code
    assert result["original_media_removed"] is False
    assert result["sanitized_messages"] == []
    assert ocr.calls == 0


def test_vision_target_is_unchanged(tmp_path: Path) -> None:
    ocr = FakeOcr()
    request = v2_request()
    request["target"]["capabilities"] = {"vision": True}
    result = call_prepare(tmp_path, request, ocr=ocr)

    assert result["status"] == "UNCHANGED"
    assert ocr.calls == 0


def test_ocr_failure_is_failed(tmp_path: Path) -> None:
    result = call_prepare(tmp_path, v2_request(), ocr=FakeOcr(fail=True))

    assert (result["status"], result["error"]["code"]) == ("FAILED", "OCR_FAILED")
    assert result["sanitized_messages"] == []


class _UncleanWorkspace(TemporaryMediaWorkspace):
    def cleanup(self) -> None:
        super().cleanup()
        raise CleanupError("cleanup could not be verified")


def test_unverified_cleanup_blocks(tmp_path: Path) -> None:
    result = call_prepare(tmp_path, v2_request(), workspace_factory=_UncleanWorkspace)

    assert (result["status"], result["error"]["code"]) == ("BLOCKED", "ORIGINAL_MEDIA_REMAINS")
    assert result["sanitized_messages"] == []


async def test_idempotency_shares_one_conversion_and_rejects_reuse(tmp_path: Path) -> None:
    ocr = FakeOcr()
    runtime, _downstream, _assets = build_test_runtime(tmp_path, ocr=ocr, vision=FakeVision())
    preparer = V2Preparer(service_provider=lambda: runtime.current().service, settings=SETTINGS)
    request = InteropV2Request.model_validate(v2_request())

    first, second = await asyncio.gather(
        preparer.prepare(request, "tenant-a"), preparer.prepare(request, "tenant-a")
    )
    assert isinstance(first, InteropV2Result) and first == second
    assert ocr.calls == 1

    reused = request.model_copy(update={"request_id": "request-2"})
    rejected = await preparer.prepare(reused, "tenant-a")
    assert rejected.error is not None and rejected.error.code == "POLICY_DENIED"
    assert rejected.request_id == "request-2"
    await preparer.prepare(request, "tenant-b")
    assert ocr.calls == 2


async def test_shared_conversion_stops_only_when_every_caller_has_left(tmp_path: Path) -> None:
    class HeldOcr(FakeOcr):
        release = asyncio.Event()

        async def extract(self, **kwargs: Any) -> Any:
            result = await super().extract(**kwargs)
            await self.release.wait()
            return result

    ocr, vision = HeldOcr(), FakeVision()
    runtime, _downstream, _assets = build_test_runtime(tmp_path, ocr=ocr, vision=vision)
    preparer = V2Preparer(service_provider=lambda: runtime.current().service, settings=SETTINGS)

    template = v2_request()

    async def caller(key: str, gone: asyncio.Event) -> InteropV2Result:
        caller_gone.set(gone)
        request = InteropV2Request.model_validate({**template, "idempotency_key": key})
        return await preparer.prepare(request, "tenant-a")

    async def pair(key: str, *leaving: int) -> list[InteropV2Result]:
        ocr.release.clear()
        before = ocr.calls
        events = [asyncio.Event(), asyncio.Event()]
        callers = [asyncio.create_task(caller(key, event)) for event in events]
        while ocr.calls == before:
            await asyncio.sleep(0.001)
        for index in leaving:
            events[index].set()
        ocr.release.set()
        return await asyncio.gather(*callers)

    kept = await pair("one-left", 0)
    assert [result.status for result in kept] == ["PREPARED", "PREPARED"]
    assert (ocr.calls, vision.calls) == (1, 1)

    stopped = await pair("both-left", 0, 1)
    assert [result.status for result in stopped] == ["FAILED", "FAILED"]
    assert all(result.error is not None and result.error.retryable for result in stopped)
    assert (ocr.calls, vision.calls) == (2, 1)

    again = await caller("both-left", asyncio.Event())
    assert again.status == "PREPARED"
    assert (ocr.calls, vision.calls) == (3, 2)


def test_settings_from_environment() -> None:
    assert v2_settings_from_environment({}) == V2Settings(None, None)
    assert v2_settings_from_environment(
        {"MEDIA_BRIDGE_V2_REGION": "KR", "MEDIA_BRIDGE_V2_SECURITY_GRADE": "CONFIDENTIAL"}
    ) == V2Settings("KR", "CONFIDENTIAL")
    with pytest.raises(ValueError):
        v2_settings_from_environment({"MEDIA_BRIDGE_V2_SECURITY_GRADE": "secret"})


def test_no_asset_pass_through_refuses_media_parts(tmp_path: Path) -> None:
    messages = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "x"}}]}]
    result = call_prepare(tmp_path, v2_request(messages=messages, assets=[]))

    assert (result["status"], result["error"]["code"]) == ("BLOCKED", "MEDIA_UNSUPPORTED")
    assert result["sanitized_messages"] == []


async def test_unexpected_error_is_a_stable_failure() -> None:
    def broken() -> Any:
        raise RuntimeError("converted text must not escape")

    preparer = V2Preparer(service_provider=broken, settings=SETTINGS)
    result = await preparer.prepare(InteropV2Request.model_validate(v2_request()), "tenant-a")

    assert result.status == "FAILED"
    assert "escape" not in result.model_dump_json()


async def test_retention_is_bounded_per_tenant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(preparation_v2, "_MAX_ENTRIES_PER_TENANT", 1)
    runtime, _downstream, _assets = build_test_runtime(tmp_path)
    preparer = V2Preparer(service_provider=lambda: runtime.current().service, settings=SETTINGS)
    first = InteropV2Request.model_validate(v2_request())
    second = InteropV2Request.model_validate(v2_request(idempotency_key="key-2"))

    assert (await preparer.prepare(first, "tenant-a")).status == "PREPARED"
    refused = await preparer.prepare(second, "tenant-a")
    assert refused.error is not None and refused.error.retryable
    assert (await preparer.prepare(second, "tenant-b")).status == "PREPARED"


async def test_results_without_a_conversion_are_not_retained(tmp_path: Path) -> None:
    runtime, _downstream, _assets = build_test_runtime(tmp_path)
    preparer = V2Preparer(service_provider=lambda: runtime.current().service, settings=SETTINGS)
    denied = InteropV2Request.model_validate(v2_request(policy={"region": "US"}))
    assert (await preparer.prepare(denied, "tenant-a")).status == "BLOCKED"
    await asyncio.sleep(0)

    corrected = InteropV2Request.model_validate(v2_request())
    assert (await preparer.prepare(corrected, "tenant-a")).status == "PREPARED"
