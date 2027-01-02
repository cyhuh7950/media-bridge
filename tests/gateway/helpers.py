from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID

from PIL import Image

from media_bridge.acquisition import MediaAcquirer
from media_bridge.assets import AssetStore
from media_bridge.backends import BackendStatus, OcrBackend, OcrResult, VisionBackend, VisionResult
from media_bridge.config_snapshot import SnapshotVerifier
from media_bridge.gate import PreRequestGate
from media_bridge.receipts import GateReceiptSigner
from media_bridge.runtime_snapshot import capability_registry_from_snapshot
from media_bridge_control.snapshots import SnapshotSigner
from media_bridge_gateway.contracts import (
    DownstreamError,
    GatewayResponse,
    SealedGatewayRequest,
)
from media_bridge_gateway.runtime import GatewayTransactionFactory, VerifiedSnapshotRuntime
from media_bridge_gateway.state import GatewayStateStore
from tests.control.snapshot_helpers import private_key_pem

TEST_PEPPER = b"p" * 32
TEST_RAW_CREDENTIAL = "mbc_gateway-client.super-secret-value"


def png_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (2, 2), color="blue").save(output, format="PNG")
    return output.getvalue()


def image_uri() -> str:
    return "data:image/png;base64," + base64.b64encode(png_bytes()).decode()


class FakeOcr:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def extract(self, **_kwargs: Any) -> OcrResult:
        self.calls += 1
        if self.fail:
            return OcrResult(BackendStatus.FAILURE, error_code="timeout")
        return OcrResult(BackendStatus.SUCCESS, text="ERROR 104")


class FakeVision:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def describe(self, **_kwargs: Any) -> VisionResult:
        self.calls += 1
        if self.fail:
            return VisionResult(BackendStatus.FAILURE, error_code="timeout")
        return VisionResult(BackendStatus.SUCCESS, description="A red terminal error")


class RecordingDownstream:
    def __init__(self) -> None:
        self.requests: list[SealedGatewayRequest] = []
        self.stream_started = asyncio.Event()
        self.stream_release = asyncio.Event()
        self.stream_error: DownstreamError | None = None
        self.stream_response_id = "resp_gateway"

    async def invoke(self, request: SealedGatewayRequest) -> GatewayResponse:
        self.requests.append(request)
        if request.payload.get("stream") is True:
            async def stream_body() -> AsyncIterator[bytes]:
                self.stream_started.set()
                yield (
                    b"event: response.created\n"
                    + (
                        '{"type":"response.created","response":{"id":"'
                        + self.stream_response_id
                        + '"}}'
                    ).encode()
                    + b"\n\n"
                )
                await self.stream_release.wait()
                if self.stream_error is not None:
                    raise self.stream_error
                yield b"data: [DONE]\n\n"

            return GatewayResponse(
                body=b"",
                content_type="text/event-stream",
                response_id=self.stream_response_id,
                status_code=200,
                stream=stream_body(),
            )
        return GatewayResponse(
            body=b'{"id":"resp_gateway","output":[]}',
            content_type="application/json",
            response_id="resp_gateway",
            status_code=200,
    )

    async def close(self) -> None:
        return None


def build_test_runtime(
    tmp_path: Path,
    *,
    ocr: OcrBackend | None = None,
    vision: VisionBackend | None = None,
    sanitizer: Any = None,
    workspace_factory: Any = None,
    state_store_factory: Callable[[], GatewayStateStore] = GatewayStateStore,
    raw_credential: str = TEST_RAW_CREDENTIAL,
    scopes: list[str] | None = None,
    analysis_route: bool = False,
    body_changes: dict[str, object] | None = None,
    speech_engines: Callable[[dict[str, Any]], Any] | None = None,
) -> tuple[VerifiedSnapshotRuntime, RecordingDownstream, AssetStore]:
    now = datetime(2026, 8, 24, tzinfo=UTC)
    signer = SnapshotSigner(key_id="gateway-key", private_key_pem=private_key_pem())
    verifier = SnapshotVerifier({"gateway-key": signer.public_key_bytes})
    digest = hmac.new(
        TEST_PEPPER,
        f"client_credential\0{raw_credential}".encode(),
        hashlib.sha256,
    ).hexdigest()
    body: dict[str, object] = {
        "registry": {
            "version": "gateway-app-test",
            "models": [
                {
                    "id": "text-model",
                    "input_modalities": ["text"],
                    "pdf_passthrough_verified": False,
                },
                {
                    "id": "vision-model",
                    "input_modalities": ["text", "image", "pdf"],
                    "pdf_passthrough_verified": True,
                },
                {
                    "id": "stale-model",
                    "input_modalities": ["text"],
                    "expires_at": (now - timedelta(seconds=1)).isoformat(),
                    "pdf_passthrough_verified": False,
                },
            ],
        },
        "providers": [],
        "policy": {"name": "default", "fail_closed": True},
        "data_plane_auth": {
            "entries": [
                {
                    "selector": raw_credential.removeprefix("mbc_").partition(".")[0],
                    "digest": digest,
                    "scopes": scopes or ["assets:write", "mcp:invoke", "responses:invoke"],
                    "revoked": False,
                }
            ]
        },
    }
    if analysis_route:
        body["providers"] = [
            {"id": "ocr", "catalog_id": "upstage-document-parse", "enabled": True},
            {"id": "vision", "catalog_id": "openai-vision", "enabled": True},
        ]
        body["routing_profiles"] = [
            {"id": "route", "enabled": True, "analysis_provider_ids": ["ocr"]}
        ]
    body.update(body_changes or {})
    snapshot = signer.sign(
        snapshot_id=UUID("00000000-0000-0000-0000-000000000001"),
        version=1,
        issued_at=now,
        body=body,
    )
    snapshot_path = tmp_path / "snapshot.json"
    snapshot_path.write_text(snapshot.model_dump_json(), encoding="utf-8")
    receipt_signer = GateReceiptSigner(secret=b"r" * 32, clock=lambda: now.timestamp())
    asset_store = AssetStore(tmp_path / "assets")
    downstream = RecordingDownstream()

    def gate_factory(candidate: Any) -> PreRequestGate:
        return PreRequestGate(
            registry=capability_registry_from_snapshot(candidate),
            acquirer=MediaAcquirer(asset_store=asset_store),
            ocr_backend=ocr or FakeOcr(),
            vision_backend=vision or FakeVision(),
            receipt_signer=receipt_signer,
            sanitizer=sanitizer,
            workspace_factory=workspace_factory,
            now=lambda: now,
            **({"speech_engine_for": speech_engines(candidate.body)} if speech_engines else {}),
        )

    factory = GatewayTransactionFactory(
        gate_factory=gate_factory,
        downstream_factory=lambda _snapshot: downstream,
        receipt_signer=receipt_signer,
        state_store_factory=state_store_factory,
        credential_pepper=TEST_PEPPER,
    )
    runtime = VerifiedSnapshotRuntime(verifier=verifier, generation_factory=factory)
    runtime.load(snapshot_path)
    return runtime, downstream, asset_store
