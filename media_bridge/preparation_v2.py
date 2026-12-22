"""Fail-closed preparation of inline images for media-bridge-interop/v2."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import secrets
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Literal

from media_bridge.contracts import Base64Source, ExtractImageContextRequest, MediaPart
from media_bridge.contracts_v2 import (
    BackendEvidence,
    InformationLossEvidence,
    InteropV2Request,
    InteropV2Result,
    PreparedMarker,
    ProvenanceEvidence,
    TokenEstimate,
    TransformationEvidence,
    V2Error,
)
from media_bridge.contracts_v2 import MediaBridgeV2ErrorCode as Code
from media_bridge.mcp_v2_server import schema_digest
from media_bridge.service import MediaBridgeService

BACKEND_ID = "media-bridge"
REGION_ENV = "MEDIA_BRIDGE_V2_REGION"
GRADE_ENV = "MEDIA_BRIDGE_V2_SECURITY_GRADE"
SECURITY_GRADES = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")

_IMAGE_SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")
_PLACEHOLDER = "￼"
_RETENTION = timedelta(seconds=30)
_MAX_ENTRIES = 1_024
_MAX_ENTRIES_PER_TENANT = 128
_MARKER_MAX_TTL_SECONDS = 300
_FAILURES: dict[str, tuple[Literal["BLOCKED", "FAILED"], Code]] = {
    "cleanup_failed": ("BLOCKED", Code.ORIGINAL_MEDIA_REMAINS),
    "ocr_failed": ("FAILED", Code.OCR_FAILED),
    "recognition_insufficient": ("FAILED", Code.OCR_FAILED),
    "vision_failed": ("FAILED", Code.VISION_BACKEND_FAILED),
    "sanitization_failed": ("FAILED", Code.SANITIZATION_FAILED),
}


@dataclass(frozen=True)
class V2Settings:
    """Where this installation processes media; unset values deny every conversion."""

    region: str | None
    security_grade: str | None


def v2_settings_from_environment(environment: Mapping[str, str]) -> V2Settings:
    region = environment.get(REGION_ENV, "").strip() or None
    grade = environment.get(GRADE_ENV, "").strip() or None
    if grade is not None and grade not in SECURITY_GRADES:
        raise ValueError(f"{GRADE_ENV} must be one of {', '.join(SECURITY_GRADES)}")
    return V2Settings(region, grade)


@dataclass(frozen=True, slots=True)
class _ConvertedImage:
    digest: str
    ocr_text: str
    description: str


@dataclass(slots=True)
class _Entry:
    fingerprint: str
    task: asyncio.Task[InteropV2Result]
    expires_at: datetime | None = None


class V2Preparer:
    def __init__(
        self,
        *,
        service_provider: Callable[[], MediaBridgeService],
        settings: V2Settings,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._service_provider = service_provider
        self._settings = settings
        self._now = now or (lambda: datetime.now(UTC))
        self._entries: dict[tuple[str, str], _Entry] = {}

    async def prepare(self, request: InteropV2Request, tenant_id: str) -> InteropV2Result:
        """Run once per tenant and idempotency key; duplicates share the same work."""

        self._evict()
        key = (tenant_id, request.idempotency_key)
        fingerprint = hashlib.sha256(request.model_dump_json().encode()).hexdigest()
        entry = self._entries.get(key)
        if entry is None:
            held = sum(1 for tenant, _key in self._entries if tenant == tenant_id)
            if len(self._entries) >= _MAX_ENTRIES or held >= _MAX_ENTRIES_PER_TENANT:
                return _stopped(request, "BLOCKED", Code.POLICY_DENIED, retryable=True)
            entry = _Entry(fingerprint, asyncio.create_task(self._guarded(request, tenant_id)))
            self._entries[key] = entry
            entry.task.add_done_callback(partial(self._retain, key, entry))
        elif not secrets.compare_digest(entry.fingerprint, fingerprint):
            return _stopped(request, "BLOCKED", Code.POLICY_DENIED)
        return await asyncio.shield(entry.task)

    def _retain(
        self,
        key: tuple[str, str],
        entry: _Entry,
        task: asyncio.Task[InteropV2Result],
    ) -> None:
        # Only a finished conversion is worth replaying; everything else is cheap to redo.
        if not task.cancelled() and task.result().status == "PREPARED":
            entry.expires_at = self._now() + _RETENTION
        elif self._entries.get(key) is entry:
            del self._entries[key]

    def _evict(self) -> None:
        now = self._now()
        for key, entry in list(self._entries.items()):
            if entry.expires_at is not None and entry.expires_at <= now:
                del self._entries[key]

    async def _guarded(self, request: InteropV2Request, tenant_id: str) -> InteropV2Result:
        try:
            return await self._prepare(request, tenant_id)
        except Exception:
            # The cause may quote the image or the converted text, so it is not kept or logged.
            return _stopped(request, "FAILED", Code.MEDIA_UNSUPPORTED)

    async def _prepare(self, request: InteropV2Request, tenant_id: str) -> InteropV2Result:
        vision = request.target.capabilities.get("vision")
        if not isinstance(vision, bool):
            return _stopped(request, "BLOCKED", Code.CAPABILITY_UNKNOWN)
        if not request.target.is_fresh(self._now()):
            return _stopped(request, "BLOCKED", Code.CAPABILITY_STALE)
        if not vision and not request.assets and not _text_only(request.canonical_messages):
            return _stopped(request, "BLOCKED", Code.MEDIA_UNSUPPORTED)
        if vision or not request.assets:
            return InteropV2Result(
                contract_version=request.contract_version,
                status="UNCHANGED",
                request_id=request.request_id,
                trace_id=request.trace_id,
                idempotency_key=request.idempotency_key,
                sanitized_messages=request.canonical_messages,
                original_media_removed=True,
                media_types=[asset.media_type_hint for asset in request.assets],
            )
        if not self._policy_allows(request):
            return _stopped(request, "BLOCKED", Code.POLICY_DENIED)

        policy = request.transformation_policy
        if len(request.assets) > policy.max_assets:
            return _stopped(request, "BLOCKED", Code.SIZE_LIMIT_EXCEEDED)
        target_index = _last_user_index(request.canonical_messages)
        if target_index is None:
            return _stopped(request, "BLOCKED", Code.MEDIA_UNSUPPORTED)
        # Check every image first, so a bad one cannot waste paid conversions of the others.
        sources: list[tuple[str, str]] = []
        for asset in request.assets:
            if asset.inline_base64 is None or asset.digest is None:
                return _stopped(request, "BLOCKED", Code.MEDIA_UNSUPPORTED)
            try:
                data = base64.b64decode(asset.inline_base64, validate=True)
            except (binascii.Error, ValueError):
                return _stopped(request, "BLOCKED", Code.MEDIA_UNSUPPORTED)
            if len(data) > policy.max_asset_bytes:
                return _stopped(request, "BLOCKED", Code.SIZE_LIMIT_EXCEEDED)
            if not _is_image(data) or _digest(data) != asset.digest:
                return _stopped(request, "BLOCKED", Code.MEDIA_UNSUPPORTED)
            sources.append((asset.inline_base64, asset.digest))

        converted: list[_ConvertedImage] = []
        for encoded, digest in sources:
            extracted = await self._service_provider().extract_image_context(
                ExtractImageContextRequest(
                    content=[MediaPart(media_type="image", source=Base64Source(data=encoded))],
                    conversion_profile="generic",
                ),
                tenant_id=tenant_id,
            )
            if extracted.status != "converted" or not extracted.original_image_removed:
                error = extracted.error.code if extracted.error is not None else ""
                status, code = _FAILURES.get(error, ("FAILED", Code.MEDIA_UNSUPPORTED))
                return _stopped(request, status, code)
            image = _ConvertedImage(
                digest, extracted.ocr_text or "", extracted.visual_description or ""
            )
            if not (image.ocr_text or image.description):
                return _stopped(request, "FAILED", Code.OCR_FAILED)
            converted.append(image)
        return self._prepared(request, target_index, converted)

    def _policy_allows(self, request: InteropV2Request) -> bool:
        policy = request.transformation_policy
        region, grade = self._settings.region, self._settings.security_grade
        return (
            region is not None
            and grade in SECURITY_GRADES
            and policy.region == region
            and policy.security_grade in SECURITY_GRADES
            and SECURITY_GRADES.index(policy.security_grade) <= SECURITY_GRADES.index(grade)
            and "text" in policy.allowed_output_modalities
            and policy.profile == "default"
            and BACKEND_ID in policy.backend_allowlist
        )

    def _prepared(
        self,
        request: InteropV2Request,
        target_index: int,
        images: list[_ConvertedImage],
    ) -> InteropV2Result:
        stages: list[tuple[str, str, str]] = []
        texts: list[str] = []
        for number, image in enumerate(images, start=1):
            label = "Image" if len(images) == 1 else f"Image {number}"
            sections = []
            stages.append((image.digest, "ocr", image.ocr_text))
            if image.ocr_text:
                sections.append(f"[{label} text]\n{image.ocr_text}")
            if image.description:
                stages.append((image.digest, "vision", image.description))
                sections.append(f"[{label} description]\n{image.description}")
            texts.append("\n\n".join(sections))

        messages = _place(request.canonical_messages, target_index, texts)
        backend_version = _package_version()
        ttl = min(request.transformation_policy.ttl_seconds, _MARKER_MAX_TTL_SECONDS)
        outputs = [(source, kind, _digest(text.encode())) for source, kind, text in stages]
        return InteropV2Result(
            contract_version=request.contract_version,
            status="PREPARED",
            request_id=request.request_id,
            trace_id=request.trace_id,
            idempotency_key=request.idempotency_key,
            sanitized_messages=messages,
            original_media_removed=True,
            asset_digests=[image.digest for image in images],
            media_types=["image"] * len(images),
            transformations=[
                TransformationEvidence(
                    kind=kind,
                    backend=BACKEND_ID,
                    version=backend_version,
                    input_digest=source,
                    output_digest=output,
                )
                for source, kind, output in outputs
            ],
            backend=BackendEvidence(id=BACKEND_ID, version=backend_version),
            provenance=[
                ProvenanceEvidence(source=BACKEND_ID, stage=kind, evidence_digest=output)
                for _source, kind, output in outputs
            ],
            confidence=None,
            warnings=["confidence_unmeasured"],
            information_loss=InformationLossEvidence(present=True, categories=["image_to_text"]),
            required_capabilities_after={"input_modalities": ["text"]},
            token_estimate=TokenEstimate(
                input=sum(len(text.encode()) for text in texts), method="utf8_bytes_upper_bound"
            ),
            prepared_marker=PreparedMarker(
                schema_digest="sha256:" + schema_digest(),
                expires_at=self._now() + timedelta(seconds=ttl),
            ),
        )


def _package_version() -> str:
    try:
        return version("nonvision-media-bridge")
    except PackageNotFoundError:
        # A source checkout has no installed metadata to report.
        return "source-checkout"


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _is_image(data: bytes) -> bool:
    return data.startswith(_IMAGE_SIGNATURES) or (
        data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    )


def _place(
    messages: list[dict[str, Any]], target_index: int, texts: list[str]
) -> list[dict[str, Any]]:
    """Put each text where its image stood, or after the last user message if unmarked."""

    placed = [dict(message) for message in messages]
    marks = sum(message["content"].count(_PLACEHOLDER) for message in messages)
    if marks != len(texts):
        original = placed[target_index]["content"]
        kept = [] if original == _PLACEHOLDER else [original]
        placed[target_index]["content"] = "\n\n".join([*kept, *texts])
        return placed
    remaining = iter(texts)
    for message in placed:
        before, *after = message["content"].split(_PLACEHOLDER)
        if after:
            pieces = [before.strip()]
            for following in after:
                pieces += [next(remaining), following.strip()]
            message["content"] = "\n\n".join(piece for piece in pieces if piece)
    return placed


def _text_only(messages: list[dict[str, Any]]) -> bool:
    # Only plain text messages are accepted, so no other part can carry media through.
    return all(
        set(message) == {"role", "content"} and isinstance(message["content"], str)
        for message in messages
    )


def _last_user_index(messages: list[dict[str, Any]]) -> int | None:
    if not _text_only(messages):
        return None
    for index in range(len(messages) - 1, -1, -1):
        if messages[index]["role"] == "user":
            return index
    return None


def _stopped(
    request: InteropV2Request,
    status: Literal["BLOCKED", "FAILED"],
    code: Code,
    *,
    retryable: bool = False,
) -> InteropV2Result:
    return InteropV2Result(
        contract_version=request.contract_version,
        status=status,
        request_id=request.request_id,
        trace_id=request.trace_id,
        idempotency_key=request.idempotency_key,
        original_media_removed=False,
        error=V2Error(code=code, message=code.value, retryable=retryable),
    )


__all__ = ["V2Preparer", "V2Settings", "v2_settings_from_environment"]
