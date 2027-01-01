"""Authenticated product Data Plane app for Responses, MCP, and assets."""

from __future__ import annotations

import asyncio
import contextvars
import hashlib
import json
import re
import time
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Any
from uuid import uuid4

from mcp.server.transport_security import TransportSecuritySettings
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import BaseRoute, Mount, Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from media_bridge.accounting_v1 import AccountingBinding, SignedAccountingEnvelope
from media_bridge.assets import AssetAccessError, AssetStore
from media_bridge.config_snapshot import SnapshotVerificationError
from media_bridge.contracts import (
    MAX_MEDIA_BYTES,
    MAX_REQUEST_BYTES,
    AnalyzeErrorImageRequest,
    AnalyzeErrorImageResult,
    ExtractImageContextRequest,
    ExtractImageContextResult,
    MediaPart,
    PrepareForModelRequest,
    PrepareForModelResult,
    SafeError,
)
from media_bridge.contracts_v2 import (
    InteropV2Request,
    InteropV2Result,
    provider_call_allowed,
)
from media_bridge.gate import ConvertedContext, caller_gone
from media_bridge.mcp_server import build_mcp_server
from media_bridge.mcp_v2_server import AccountingTools, build_mcp_v2_server
from media_bridge.media_policy import (
    GRADE_HEADER,
    MEDIA_POLICY_DENIED_CODE,
    MEDIA_POLICY_DENIED_MESSAGE,
    REGION_HEADER,
    V2Settings,
)
from media_bridge.openai_chat import (
    ChatNormalizationError,
    chat_request_to_responses,
    chat_response_from_responses,
    chat_stream_from_responses,
)
from media_bridge.preparation_v2 import V2Preparer
from media_bridge.service import MediaBridgeService
from media_bridge_gateway.accounted_v2 import AccountedV2Service
from media_bridge_gateway.auth import CredentialAuthenticationError
from media_bridge_gateway.chat_provider import OUTPUT_LIMIT_CODE
from media_bridge_gateway.contracts import DataPlaneSubject, DownstreamError
from media_bridge_gateway.events import (
    GatewayEvent,
    GatewayEventSink,
    NullGatewayEventSink,
    emit_safely,
    latency_bucket,
    log_rejected_fields,
    log_stream_failure,
    size_bucket,
)
from media_bridge_gateway.provider_accounting import (
    ProviderRequestContext,
    current_provider_request,
)
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from media_bridge_gateway.runtime import (
    GatewayGeneration,
    SnapshotFileReloader,
    VerifiedSnapshotRuntime,
)

current_generation: contextvars.ContextVar[GatewayGeneration | None] = contextvars.ContextVar(
    "media_bridge_gateway_generation",
    default=None,
)
current_subject: contextvars.ContextVar[DataPlaneSubject | None] = contextvars.ContextVar(
    "media_bridge_gateway_subject",
    default=None,
)
# The region and security grade headers of the current request, each with every value sent.
current_media_declaration: contextvars.ContextVar[tuple[list[str], list[str]]] = (
    contextvars.ContextVar("media_bridge_gateway_media_declaration", default=([], []))
)
current_event_status: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "media_bridge_gateway_event_status",
    default=None,
)
current_event_model: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "media_bridge_gateway_event_model",
    default=None,
)
# A streamed body is sent from a task of its own, where setting a context variable is lost
# to the middleware. Both sides share this list instead.
current_stream_failures: contextvars.ContextVar[list[str] | None] = contextvars.ContextVar(
    "media_bridge_gateway_stream_failures",
    default=None,
)


def _error(code: str, message: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        {
            "error": {
                "message": message,
                "type": "media_bridge_error",
                "code": code,
            }
        },
        status_code=status_code,
    )


def _resolve_public_request(
    payload: object, generation: GatewayGeneration | None
) -> dict[str, object]:
    if generation is None:
        raise RuntimeError("gateway_unavailable")
    if not isinstance(payload, dict):
        raise ValueError("request must be an object")
    resolved = dict(payload)
    requested = resolved.get("model")
    if requested is None or requested == "auto":
        if generation.auto_model is None:
            raise LookupError("model_unavailable")
        # Resolve only to a public model backed by an enabled LLM Provider.
        # Analysis-only targets are not valid downstream generation models.
        resolved["model"] = generation.auto_model
    elif not isinstance(requested, str) or requested not in generation.models:
        raise LookupError("model_not_found")
    effort = resolved.get("reasoning_effort")
    if effort is not None and effort not in {"low", "medium", "high"}:
        log_rejected_fields(["reasoning_effort"], model=str(resolved["model"]))
        raise ValueError("reasoning_effort must be low, medium, or high")
    return resolved


def enforce_v2_provider_boundary(result: InteropV2Result) -> None:
    """Raise before a provider call unless v2 has removed original media."""

    if not provider_call_allowed(result):
        raise ValueError("v2 result is not authorized for provider execution")


# nginx otherwise holds small pieces until its 16 KiB TLS buffer is full.
_STREAM_HEADERS = {"X-Accel-Buffering": "no"}
# Callers may hang up on this event, before the stream itself has wound down.
_LAST_STREAM_EVENT = re.compile(
    rb"^(?:event: response\.(?:completed|incomplete)|data: \[DONE\])\r?$", re.MULTILINE
)
_STOP_WHEN_CALLER_LEAVES = frozenset(
    {"/v1/chat/completions", "/v1/responses", "/v1/prepare", "/mcp", "/mcp/v2"}
)


def _stream_failed(code: str) -> None:
    failures = current_stream_failures.get()
    if failures is not None:
        failures.append(code)
    log_stream_failure(code, model=current_event_model.get())


@asynccontextmanager
async def _noticing_disconnect(receive: Receive) -> AsyncIterator[Receive]:
    """Let image conversion stop once the caller leaves; the server itself never says so."""

    gone = asyncio.Event()
    watcher: asyncio.Task[None] | None = None

    async def watch() -> None:
        while (await receive())["type"] != "http.disconnect":
            pass
        gone.set()

    async def forward() -> Message:
        nonlocal watcher
        if watcher is not None:
            await gone.wait()
            return {"type": "http.disconnect"}
        message = await receive()
        if message["type"] == "http.disconnect":
            gone.set()
        elif not message.get("more_body", False):
            watcher = asyncio.create_task(watch())
        return message

    token = caller_gone.set(gone)
    try:
        yield forward
    finally:
        caller_gone.reset(token)
        if watcher is not None:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)


class DataPlaneAuthMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        runtime: VerifiedSnapshotRuntime,
        rate_limiter: CredentialRouteRateLimiter,
        event_sink: GatewayEventSink,
        request_id_factory: Callable[[], str],
        monotonic: Callable[[], float],
        snapshot_reloader: SnapshotFileReloader | None,
    ) -> None:
        self._app = app
        self._runtime = runtime
        self._rate_limiter = rate_limiter
        self._event_sink = event_sink
        self._request_id_factory = request_id_factory
        self._monotonic = monotonic
        self._snapshot_reloader = snapshot_reloader

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        path = str(scope.get("path", ""))
        route_security = self._route_security(path)
        if route_security is None:
            await _error("not_found", "Gateway route was not found.", 404)(
                scope,
                receive,
                send,
            )
            return
        required_scope, route_key = route_security
        request_id = self._request_id_factory()
        started_at = self._monotonic()
        header_values: dict[str, list[str]] = {}
        for key, value in scope.get("headers", []):
            header_values.setdefault(key.decode("latin-1").lower(), []).append(
                value.decode("latin-1")
            )
        if len(header_values.get("authorization", [])) > 1 or len(
            header_values.get("cookie", [])
        ) > 1:
            await _error(
                "credential_invalid",
                "Data-plane credential was rejected.",
                401,
            )(scope, receive, send)
            self._emit(
                request_id=request_id,
                route_key=route_key,
                status_code="credential_invalid",
                model_id=None,
                policy_version=None,
                started_at=started_at,
                request_size=0,
            )
            return
        headers = {key: values[0] for key, values in header_values.items() if values}
        request_size = self._request_size(headers.get("content-length"))
        if self._snapshot_reloader is not None:
            self._snapshot_reloader.refresh_if_changed()
        try:
            generation = self._runtime.current()
            subject = generation.credential_verifier.authenticate(
                authorization=headers.get("authorization"),
                required_scope=required_scope,
                cookie_header=headers.get("cookie"),
            )
        except SnapshotVerificationError:
            await _error(
                "gateway_unavailable",
                "No valid Gateway snapshot is available.",
                503,
            )(scope, receive, send)
            self._emit(
                request_id=request_id,
                route_key=route_key,
                status_code="gateway_unavailable",
                model_id=None,
                policy_version=None,
                started_at=started_at,
                request_size=request_size,
            )
            return
        except CredentialAuthenticationError as error:
            auth_status = 403 if error.code == "admin_session_not_allowed" else 401
            await _error(error.code, "Data-plane credential was rejected.", auth_status)(
                scope,
                receive,
                send,
            )
            self._emit(
                request_id=request_id,
                route_key=route_key,
                status_code=error.code,
                model_id=None,
                policy_version=generation.version,
                started_at=started_at,
                request_size=request_size,
            )
            return
        if not self._rate_limiter.allow(subject.credential_selector, route_key):
            await _error("rate_limited", "Data-plane rate limit was exceeded.", 429)(
                scope,
                receive,
                send,
            )
            self._emit(
                request_id=request_id,
                route_key=route_key,
                status_code="rate_limited",
                model_id=None,
                policy_version=generation.version,
                started_at=started_at,
                request_size=request_size,
                tenant_id=subject.tenant_id,
            )
            return
        generation_token = current_generation.set(generation)
        subject_token = current_subject.set(subject)
        declaration_token = current_media_declaration.set((
            header_values.get(REGION_HEADER.lower(), []),
            header_values.get(GRADE_HEADER.lower(), []),
        ))
        event_status_token = current_event_status.set(None)
        event_model_token = current_event_model.set(None)
        stream_failures: list[str] = []
        stream_failures_token = current_stream_failures.set(stream_failures)
        request_digest = hashlib.sha256(request_id.encode()).hexdigest()
        accounting_token = current_provider_request.set(ProviderRequestContext(
            tenant_id=subject.tenant_id, request_id=request_id,
            canonical_request_digest=request_digest, trace_digest=request_digest,
            policy_version=generation.version,
        ))
        response_status = 500
        body_finished = False

        async def capture_status(message: Message) -> None:
            nonlocal response_status, body_finished
            if message.get("type") == "http.response.start":
                status = message.get("status")
                if isinstance(status, int):
                    response_status = status
            await send(message)
            if message.get("type") == "http.response.body" and (
                not message.get("more_body", False)
                or _LAST_STREAM_EVENT.search(message.get("body", b""))
            ):
                body_finished = True

        try:
            if path in _STOP_WHEN_CALLER_LEAVES:
                async with _noticing_disconnect(receive) as forward:
                    await self._app(scope, forward, capture_status)
            else:
                await self._app(scope, receive, capture_status)
        finally:
            status_code = current_event_status.get()
            model_id = current_event_model.get()
            if stream_failures:
                status_code = stream_failures[0]
            elif status_code == "completed" and not body_finished:
                # The caller left, or the stream broke without a named error.
                status_code = "stream_interrupted"
            self._emit(
                request_id=request_id,
                route_key=route_key,
                status_code=(
                    status_code
                    if isinstance(status_code, str)
                    else f"http_{response_status}"
                ),
                model_id=model_id if isinstance(model_id, str) else None,
                policy_version=generation.version,
                started_at=started_at,
                request_size=request_size,
                tenant_id=subject.tenant_id,
            )
            current_stream_failures.reset(stream_failures_token)
            current_event_model.reset(event_model_token)
            current_event_status.reset(event_status_token)
            current_media_declaration.reset(declaration_token)
            current_subject.reset(subject_token)
            current_generation.reset(generation_token)
            current_provider_request.reset(accounting_token)

    def _emit(
        self,
        *,
        request_id: str,
        route_key: str,
        status_code: str,
        model_id: str | None,
        policy_version: int | None,
        started_at: float,
        request_size: int,
        tenant_id: str | None = None,
    ) -> None:
        event_type = {
            "/assets": "gateway.assets",
            "/status": "gateway.status",
            "/v1/prepare": "gateway.prepare",
            "/v1/models": "gateway.models",
            "/v1/responses": "gateway.responses",
            "/v1/chat/completions": "gateway.responses",
            "/mcp": "gateway.mcp",
            "/mcp/v2": "gateway.mcp",
        }[route_key]
        elapsed = max(0.0, self._monotonic() - started_at)
        emit_safely(
            self._event_sink,
            GatewayEvent(
                request_id=request_id,
                event_type=event_type,
                model_id=model_id,
                policy_version=policy_version,
                status_code=status_code,
                latency_bucket=latency_bucket(elapsed),
                size_bucket=size_bucket(request_size),
                elapsed_ms=int(elapsed * 1000),
                tenant_id=tenant_id,
            ),
        )

    @staticmethod
    def _request_size(content_length: str | None) -> int:
        try:
            return max(0, int(content_length or "0"))
        except ValueError:
            return 0

    @staticmethod
    def _route_security(path: str) -> tuple[str, str] | None:
        if path == "/assets" or path.startswith("/assets/"):
            return "assets:write", "/assets"
        if path == "/status":
            return "mcp:invoke", "/status"
        if path == "/v1/prepare":
            return "mcp:invoke", "/v1/prepare"
        if path == "/v1/models":
            return "responses:invoke", "/v1/models"
        if path == "/v1/responses":
            return "responses:invoke", "/v1/responses"
        if path == "/v1/chat/completions":
            return "responses:invoke", "/v1/chat/completions"
        if path == "/mcp":
            return "mcp:invoke", "/mcp"
        if path == "/mcp/v2":
            return "mcp:invoke", "/mcp/v2"
        return None


class RuntimeBoundMediaBridgeService(MediaBridgeService):
    """Resolve the same request-bound generation for every MCP tool call."""

    def __init__(self, runtime: VerifiedSnapshotRuntime) -> None:
        self._runtime = runtime

    def _current_service(self) -> MediaBridgeService:
        generation = current_generation.get() or self._runtime.current()
        return generation.service

    async def prepare_for_model(
        self,
        request: PrepareForModelRequest,
        *,
        tenant_id: str,
    ) -> PrepareForModelResult:
        return await self._current_service().prepare_for_model(request, tenant_id=tenant_id)

    async def extract_image_context(
        self,
        request: ExtractImageContextRequest,
        *,
        tenant_id: str,
    ) -> ExtractImageContextResult:
        return await self._current_service().extract_image_context(request, tenant_id=tenant_id)

    async def extract_images_apart(
        self, images: Sequence[MediaPart], *, tenant_id: str
    ) -> list[ConvertedContext]:
        return await self._current_service().extract_images_apart(images, tenant_id=tenant_id)

    async def analyze_error_image(
        self,
        request: AnalyzeErrorImageRequest,
        *,
        tenant_id: str,
    ) -> AnalyzeErrorImageResult:
        return await self._current_service().analyze_error_image(request, tenant_id=tenant_id)


def _media_policy_error(
    request: PrepareForModelRequest | ExtractImageContextRequest, settings: V2Settings
) -> SafeError | None:
    """Deny attached media unless the caller declared a region and grade allowed here."""

    if not any(isinstance(part, MediaPart) for part in request.content):
        return None
    if settings.allows_declared(*current_media_declaration.get()):
        return None
    return SafeError(code=MEDIA_POLICY_DENIED_CODE, message=MEDIA_POLICY_DENIED_MESSAGE)


class PolicyCheckedMediaBridgeService(RuntimeBoundMediaBridgeService):
    """The v1 MCP tools, with media denied before any provider is called."""

    def __init__(self, runtime: VerifiedSnapshotRuntime, settings: V2Settings) -> None:
        super().__init__(runtime)
        self._settings = settings

    async def prepare_for_model(
        self,
        request: PrepareForModelRequest,
        *,
        tenant_id: str,
    ) -> PrepareForModelResult:
        denied = _media_policy_error(request, self._settings)
        if denied is None:
            return await super().prepare_for_model(request, tenant_id=tenant_id)
        kinds = {part.media_type for part in request.content if isinstance(part, MediaPart)}
        return PrepareForModelResult(
            action="blocked",
            target_model=request.target.registry_id,
            contains_media=True,
            contains_image="image" in kinds,
            contains_pdf="pdf" in kinds,
            target_supports_vision=None,
            sanitized_text=None,
            original_image_removed=False,
            error=denied,
        )

    async def extract_image_context(
        self,
        request: ExtractImageContextRequest,
        *,
        tenant_id: str,
    ) -> ExtractImageContextResult:
        denied = _media_policy_error(request, self._settings)
        if denied is None:
            return await super().extract_image_context(request, tenant_id=tenant_id)
        return ExtractImageContextResult(
            status="blocked",
            media_type=request.conversion_profile,
            media_modalities=[],
            ocr_text=None,
            visual_description=None,
            structured_context=None,
            original_image_removed=False,
            error=denied,
        )

    async def analyze_error_image(
        self,
        request: AnalyzeErrorImageRequest,
        *,
        tenant_id: str,
    ) -> AnalyzeErrorImageResult:
        denied = _media_policy_error(request, self._settings)
        if denied is None:
            return await super().analyze_error_image(request, tenant_id=tenant_id)
        return AnalyzeErrorImageResult(
            status="blocked",
            analysis_backend=request.analysis_backend,
            analysis=None,
            structured_context=None,
            original_image_removed=False,
            error=denied,
        )


def _tenant_provider() -> str:
    subject = current_subject.get()
    if subject is None:
        raise RuntimeError("authenticated Data Plane subject is unavailable")
    return subject.tenant_id


def build_gateway_app(
    *,
    runtime: VerifiedSnapshotRuntime,
    asset_store: AssetStore,
    rate_limiter: CredentialRouteRateLimiter,
    max_upload_bytes: int = MAX_MEDIA_BYTES,
    max_prepare_body_bytes: int = MAX_REQUEST_BYTES,
    max_responses_body_bytes: int = MAX_REQUEST_BYTES,
    event_sink: GatewayEventSink | None = None,
    request_id_factory: Callable[[], str] | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    snapshot_reloader: SnapshotFileReloader | None = None,
    v2_allowed_hosts: tuple[str, ...] = (),
    v2_settings: V2Settings | None = None,
    accounting: AccountedV2Service | None = None,
) -> ASGIApp:
    if min(max_upload_bytes, max_prepare_body_bytes, max_responses_body_bytes) < 1:
        raise ValueError("Gateway body limits must be positive")
    media_settings = v2_settings or V2Settings(None, None)

    def media_allowed() -> bool:
        return media_settings.allows_declared(*current_media_declaration.get())

    async def status(_: Request) -> JSONResponse:
        generation = current_generation.get()
        if generation is None:
            return _error("gateway_unavailable", "Gateway is unavailable.", 503)
        return JSONResponse({"status": "ready", "snapshot_version": generation.version})

    async def models(_: Request) -> JSONResponse:
        generation = current_generation.get()
        if generation is None:
            return _error("gateway_unavailable", "Gateway is unavailable.", 503)
        configured = generation.models
        return JSONResponse(
            {
                "object": "list",
                "data": [
                    {"id": model_id, "object": "model", "owned_by": "media-bridge"}
                    for model_id in configured
                ],
            }
        )

    async def upload_asset(request: Request) -> JSONResponse:
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > max_upload_bytes:
                return _error("upload_too_large", "Asset exceeded the upload limit.", 413)
        subject = current_subject.get()
        if subject is None or not body:
            return _error("upload_rejected", "Asset upload was rejected.", 400)
        try:
            asset_id = asset_store.put(
                tenant_id=subject.tenant_id,
                data=bytes(body),
                filename=request.headers.get("x-filename"),
                declared_mime=request.headers.get("content-type"),
            )
        except AssetAccessError:
            return _error("upload_rejected", "Asset upload was rejected.", 400)
        return JSONResponse({"asset_id": asset_id}, status_code=201)

    async def delete_asset(request: Request) -> Response:
        subject = current_subject.get()
        if subject is None:
            return _error("gateway_unavailable", "Gateway is unavailable.", 503)
        try:
            asset_store.delete(
                asset_id=str(request.path_params["asset_id"]),
                tenant_id=subject.tenant_id,
            )
        except AssetAccessError:
            return _error(
                "asset_cleanup_failed",
                "Asset cleanup could not be verified.",
                500,
            )
        return Response(status_code=204)

    async def prepare(request: Request) -> Response:
        content_type = request.headers.get("content-type", "").partition(";")[0].lower()
        if content_type != "application/json":
            return _error(
                "unsupported_content_type",
                "Prepare request must use application/json.",
                415,
            )
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > max_prepare_body_bytes:
                return _error(
                    "request_too_large",
                    "Prepare request exceeded the configured limit.",
                    413,
                )
        try:
            payload = PrepareForModelRequest.model_validate_json(bytes(body))
        except (ValidationError, ValueError):
            return _error("invalid_request", "Prepare request is invalid.", 400)
        generation = current_generation.get()
        subject = current_subject.get()
        if generation is None or subject is None:
            return _error("gateway_unavailable", "Gateway is unavailable.", 503)
        denied = _media_policy_error(payload, media_settings)
        if denied is not None:
            current_event_status.set(denied.code)
            return _error(denied.code, denied.message, 403)
        result = await generation.service.prepare_for_model(
            payload,
            tenant_id=subject.tenant_id,
        )
        current_event_status.set(
            result.error.code if result.error is not None else result.action
        )
        current_event_model.set(result.target_model)
        return JSONResponse(result.model_dump(mode="json"))

    async def responses(request: Request) -> Response:
        content_type = request.headers.get("content-type", "").partition(";")[0].lower()
        if content_type != "application/json":
            return _error(
                "unsupported_content_type",
                "Responses request must use application/json.",
                415,
            )
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > max_responses_body_bytes:
                return _error(
                    "request_too_large",
                    "Responses request exceeded the configured limit.",
                    413,
                )
        try:
            payload = _resolve_public_request(json.loads(bytes(body)), current_generation.get())
        except LookupError as error:
            return _error(str(error), "The requested public model is unavailable.", 404)
        except RuntimeError:
            return _error("gateway_unavailable", "Gateway is unavailable.", 503)
        except ValueError:
            return _error("invalid_request", "Responses request is invalid.", 400)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _error("invalid_json", "Responses request is not valid JSON.", 400)
        generation = current_generation.get()
        subject = current_subject.get()
        if generation is None or subject is None:
            return _error("gateway_unavailable", "Gateway request context is unavailable.", 503)
        result = await generation.transaction.invoke(
            payload, subject=subject, media_allowed=media_allowed()
        )
        current_event_status.set(
            result.warning.code
            if result.warning is not None
            else "completed"
            if result.status == "completed"
            else result.error.code
            if result.error is not None
            else "gateway_failed"
        )
        if result.gate_result is not None:
            current_event_model.set(result.gate_result.target_model)
        if result.status == "completed" and result.response is not None:
            gateway_response = result.response
            response_headers = (
                {"Media-Bridge-State": "unavailable"}
                if result.warning is not None
                and result.warning.code == "state_persistence_failed"
                else None
            )
            if gateway_response.stream is not None:
                source_stream = gateway_response.stream

                async def safe_stream() -> AsyncIterator[bytes]:
                    try:
                        async for chunk in source_stream:
                            yield chunk
                    except DownstreamError as stream_error:
                        _stream_failed(stream_error.code)
                        event = json.dumps(
                            {
                                "type": "media_bridge.error",
                                "error": {
                                    "code": stream_error.code,
                                    "message": stream_error.safe_message,
                                },
                            },
                            separators=(",", ":"),
                        )
                        yield f"event: media_bridge.error\ndata: {event}\n\n".encode()

                return StreamingResponse(
                    safe_stream(),
                    status_code=gateway_response.status_code,
                    media_type=gateway_response.content_type,
                    headers={**_STREAM_HEADERS, **(response_headers or {})},
                )
            return Response(
                content=gateway_response.body,
                status_code=gateway_response.status_code,
                media_type=gateway_response.content_type,
                headers=response_headers,
            )
        if result.error is None:
            return _error("gateway_failed", "Gateway failed safely.", 500)
        return _error(result.error.code, result.error.message, result.http_status)

    async def chat_completions(request: Request) -> Response:
        content_type = request.headers.get("content-type", "").partition(";")[0].lower()
        if content_type != "application/json":
            return _error(
                "unsupported_content_type",
                "Chat Completions request must use application/json.",
                415,
            )
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > max_responses_body_bytes:
                return _error(
                    "request_too_large",
                    "Chat Completions request exceeded the configured limit.",
                    413,
                )
        try:
            responses_payload = chat_request_to_responses(
                _resolve_public_request(json.loads(bytes(body)), current_generation.get())
            )
        except LookupError as error:
            return _error(str(error), "The requested public model is unavailable.", 404)
        except RuntimeError:
            return _error("gateway_unavailable", "Gateway is unavailable.", 503)
        except ValueError:
            return _error("invalid_request", "Chat Completions request is invalid.", 400)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _error("invalid_json", "Chat Completions request is not valid JSON.", 400)
        except ChatNormalizationError as error:
            return _error(error.code, error.safe_message, 400)
        generation = current_generation.get()
        subject = current_subject.get()
        if generation is None or subject is None:
            return _error("gateway_unavailable", "Gateway request context is unavailable.", 503)
        result = await generation.transaction.invoke(
            responses_payload, subject=subject, media_allowed=media_allowed()
        )
        current_event_status.set(
            result.warning.code
            if result.warning is not None
            else "completed"
            if result.status == "completed"
            else result.error.code
            if result.error is not None
            else "gateway_failed"
        )
        if result.gate_result is not None:
            current_event_model.set(result.gate_result.target_model)
        if result.status == "completed" and result.response is not None:
            gateway_response = result.response
            model = str(responses_payload["model"])
            if gateway_response.stream is not None:
                options = responses_payload.get("stream_options")
                include_usage = isinstance(options, dict) and options.get("include_usage") is True
                source_stream = gateway_response.stream

                async def safe_chat_stream() -> AsyncIterator[bytes]:
                    try:
                        async for chunk in chat_stream_from_responses(
                            source_stream,
                            response_id=gateway_response.response_id,
                            request_model=model,
                            include_usage=include_usage,
                        ):
                            yield chunk
                    except (DownstreamError, ValueError) as error:
                        code = error.code if isinstance(error, DownstreamError) else "stream_failed"
                        _stream_failed(code)
                        message = (
                            str(error) if code == OUTPUT_LIMIT_CODE else "Model stream failed."
                        )
                        body = {"error": {"code": code, "message": message}}
                        yield f"data: {json.dumps(body, separators=(',', ':'))}\n\n".encode()

                return StreamingResponse(
                    safe_chat_stream(),
                    status_code=gateway_response.status_code,
                    media_type="text/event-stream",
                    headers=_STREAM_HEADERS,
                )
            try:
                converted = chat_response_from_responses(
                    gateway_response.body,
                    request_model=model,
                )
            except ValueError:
                current_event_status.set("invalid_downstream_response")
                return _error(
                    "invalid_downstream_response",
                    "Responses gateway returned an invalid response.",
                    502,
                )
            return Response(
                content=converted,
                status_code=gateway_response.status_code,
                media_type="application/json",
            )
        if result.error is None:
            return _error("gateway_failed", "Gateway failed safely.", 500)
        return _error(result.error.code, result.error.message, result.http_status)

    service = RuntimeBoundMediaBridgeService(runtime)
    server = build_mcp_server(
        PolicyCheckedMediaBridgeService(runtime, media_settings), tenant_provider=_tenant_provider
    )
    mcp_app = server.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        max_request_body_size=MAX_REQUEST_BYTES,
    )
    preparer = V2Preparer(
        service_provider=lambda: service,
        settings=media_settings,
    )
    active_event_sink = event_sink or NullGatewayEventSink()

    async def prepare_v2(request: InteropV2Request, tenant_id: str) -> InteropV2Result:
        subject = current_subject.get()
        if (accounting is not None and subject and "accounting:invoke" in subject.scopes
                and request.mode == "eoul"):
            raise ValueError("accounted Eoul conversion requires a signed ticket")
        started = monotonic()
        context = current_provider_request.get()
        token = None
        if context is not None:
            token = current_provider_request.set(replace(
                context,
                canonical_request_digest=hashlib.sha256(request.request_id.encode()).hexdigest(),
                trace_digest=hashlib.sha256(request.trace_id.encode()).hexdigest(),
                binding_digest=hashlib.sha256(request.model_dump_json().encode()).hexdigest(),
                mode=request.mode,
            ))
        try:
            result = await preparer.prepare(request, tenant_id)
        finally:
            if token is not None:
                current_provider_request.reset(token)
        generation = current_generation.get()
        elapsed = max(0.0, monotonic() - started)
        emit_safely(
            active_event_sink,
            GatewayEvent(
                request_id=uuid4().hex,
                event_type="gateway.prepare_v2",
                model_id=None,
                policy_version=generation.version if generation else None,
                status_code=(
                    result.error.code.value.lower() if result.error else result.status.lower()
                ),
                latency_bucket=latency_bucket(elapsed),
                size_bucket=None,
                elapsed_ms=int(elapsed * 1000),
                tenant_id=tenant_id,
                canonical_request_digest=hashlib.sha256(request.request_id.encode()).hexdigest(),
                trace_digest=hashlib.sha256(request.trace_id.encode()).hexdigest(),
            ),
        )
        return result

    def accounting_context() -> tuple[str, int, str | None]:
        subject, generation = current_subject.get(), current_generation.get()
        if subject is None or generation is None or "accounting:invoke" not in subject.scopes:
            raise ValueError("accounting scope unavailable")
        return subject.tenant_id, generation.version, generation.gate.analysis_profile

    async def quote_accounting(binding: AccountingBinding) -> dict[str, Any]:
        try:
            tenant, revision, analysis_profile = accounting_context()
            assert accounting is not None
            quote = await asyncio.to_thread(
                accounting.quote, binding, tenant, revision, analysis_profile
            )
            return {"state": "QUOTED", "quote": quote.model_dump(mode="json")}
        except Exception:
            return {"state": "ACCOUNTING_REJECTED"}

    async def prepare_accounted(request: InteropV2Request, quote: SignedAccountingEnvelope,
                                ticket: SignedAccountingEnvelope) -> dict[str, Any]:
        try:
            tenant, revision, analysis_profile = accounting_context()
            assert accounting is not None
            return await accounting.prepare(request, quote, ticket, tenant_id=tenant,
                                            policy_revision=revision, convert=preparer.prepare,
                                            analysis_profile=analysis_profile)
        except Exception:
            return {"state": "ACCOUNTING_REJECTED", "result": None, "receipt": None}

    async def get_accounting_receipt(idempotency_digest: str) -> dict[str, Any]:
        try:
            tenant, _revision, _profile = accounting_context()
            assert accounting is not None
            return await asyncio.to_thread(accounting.receipt, idempotency_digest, tenant)
        except Exception:
            return {"state": "ACCOUNTING_REJECTED", "receipt": None}

    async def get_accounting_corrections(idempotency_digest: str) -> dict[str, Any]:
        try:
            tenant, _revision, _profile = accounting_context()
            assert accounting is not None
            return await asyncio.to_thread(accounting.corrections, idempotency_digest, tenant)
        except Exception:
            return {"state": "ACCOUNTING_REJECTED", "corrections": []}

    tools = (
        AccountingTools(
            quote_accounting, prepare_accounted, get_accounting_receipt, get_accounting_corrections
        )
        if accounting else None
    )
    v2_server = build_mcp_v2_server(prepare_v2, tenant_provider=_tenant_provider, accounting=tools)
    v2_app = v2_server.streamable_http_app(
        streamable_http_path="/mcp/v2",
        json_response=True,
        stateless_http=True,
        max_request_body_size=MAX_REQUEST_BYTES,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*", *v2_allowed_hosts],
            allowed_origins=[],
        ),
    )
    routes: list[BaseRoute] = [
        Route("/status", status, methods=["GET"]),
        Route("/v1/models", models, methods=["GET"]),
        Route("/assets", upload_asset, methods=["POST"]),
        Route("/assets/{asset_id:str}", delete_asset, methods=["DELETE"]),
        Route("/v1/prepare", prepare, methods=["POST"]),
        Route("/v1/responses", responses, methods=["POST"]),
        Route("/v1/chat/completions", chat_completions, methods=["POST"]),
        *v2_app.routes,
        Mount("/", app=mcp_app),
    ]

    @asynccontextmanager
    async def lifespan(application: Starlette) -> AsyncIterator[None]:
        # Each MCP app owns a session manager; both must run.
        async with (
            mcp_app.router.lifespan_context(application),
            v2_app.router.lifespan_context(application),
        ):
            yield

    app = Starlette(routes=routes, lifespan=lifespan)
    app.router.redirect_slashes = False
    return DataPlaneAuthMiddleware(
        app,
        runtime=runtime,
        rate_limiter=rate_limiter,
        event_sink=active_event_sink,
        request_id_factory=request_id_factory or (lambda: uuid4().hex),
        monotonic=monotonic,
        snapshot_reloader=snapshot_reloader,
    )


__all__ = ["build_gateway_app", "current_generation", "current_subject"]
