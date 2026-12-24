"""Fail-closed pre-request gate for every downstream model invocation."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Protocol

from media_bridge.acquisition import MediaAcquirer
from media_bridge.backends import BackendStatus, OcrBackend, VisionBackend
from media_bridge.capabilities import CapabilityRegistry, CapabilityResolution, CapabilityState
from media_bridge.contracts import (
    Base64Source,
    ContentPart,
    MediaPart,
    PrepareForModelRequest,
    PrepareForModelResult,
    SafeError,
    TextPart,
)
from media_bridge.detector import detect_media
from media_bridge.pdf_pipeline import (
    PdfiumPageRenderer,
    PdfPageRenderer,
    PdfRenderingError,
    RenderedPdfPage,
)
from media_bridge.receipts import GateReceiptSigner, ReceiptBinding
from media_bridge.sanitizer import sanitize_model_text
from media_bridge.workspace import CleanupError, TemporaryMediaWorkspace

ConversionProfile = Literal["generic", "error_screenshot", "document"]
# How many media items of one request are converted at the same time unless configured.
DEFAULT_PARALLEL_MEDIA = 4


class Departure(Protocol):
    def is_set(self) -> bool: ...


# Set once the caller of the current request has disconnected, so nobody will read the result.
caller_gone: ContextVar[Departure | None] = ContextVar("caller_gone", default=None)
# Which media item of the request, counted from zero, the current backend call belongs to.
current_media_position: ContextVar[int | None] = ContextVar("media_position", default=None)
# The event loop keeps only weak references to tasks; these may outlive a cancelled request.
_conversions: set[asyncio.Task[None]] = set()


class Sanitizer(Protocol):
    def __call__(
        self,
        text: str,
        *,
        forbidden_locators: Iterable[str] = (),
        max_length: int = 200_000,
    ) -> str: ...


class GateFailureError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message


@dataclass(frozen=True, slots=True)
class DownstreamPayload:
    target_id: str
    capability: str
    action: str
    content: tuple[ContentPart, ...]
    input_digest: str
    output_digest: str
    receipt: str

    @property
    def binding(self) -> ReceiptBinding:
        return ReceiptBinding(
            target_id=self.target_id,
            capability=self.capability,
            input_digest=self.input_digest,
            output_digest=self.output_digest,
            action=self.action,
        )


@dataclass(frozen=True, slots=True)
class GateOutcome:
    public: PrepareForModelResult
    prepared: DownstreamPayload | None


@dataclass(frozen=True, slots=True)
class ConvertedContext:
    ocr_text: str
    visual_description: str
    structured_context: str
    media_modalities: tuple[Literal["image", "pdf"], ...]


@dataclass(frozen=True, slots=True)
class _ConvertedMedia:
    media_type: Literal["image", "pdf"]
    ocr_sections: list[str]
    description_sections: list[str]
    converted_sections: list[str]
    forbidden_locators: list[str]


class _ConversionStoppedError(Exception):
    """The request failed or was abandoned, so this item goes no further."""


def _canonical_digest(value: object) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def digest_content(content: tuple[ContentPart, ...]) -> str:
    return _canonical_digest([part.model_dump(mode="json") for part in content])


class PreRequestGate:
    """Resolve capability and prepare one signed downstream payload or block."""

    def __init__(
        self,
        *,
        registry: CapabilityRegistry,
        acquirer: MediaAcquirer,
        ocr_backend: OcrBackend,
        vision_backend: VisionBackend,
        receipt_signer: GateReceiptSigner,
        sanitizer: Sanitizer | None = None,
        workspace_factory: Callable[[], TemporaryMediaWorkspace] | None = None,
        pdf_renderer: PdfPageRenderer | None = None,
        now: Callable[[], datetime] | None = None,
        parallel_media: int = DEFAULT_PARALLEL_MEDIA,
    ) -> None:
        self._registry = registry
        self.parallel_media = parallel_media
        self._acquirer = acquirer
        self._ocr_backend = ocr_backend
        self._vision_backend = vision_backend
        self.analysis_profile: Literal["generic", "document"] | None = "generic"
        self._receipt_signer = receipt_signer
        self._sanitizer = sanitizer or sanitize_model_text
        self._workspace_factory = workspace_factory or TemporaryMediaWorkspace
        self._pdf_renderer = pdf_renderer or PdfiumPageRenderer()
        self._now = now or (lambda: datetime.now(UTC))

    def resolve_capability(self, target_id: str) -> CapabilityResolution:
        return self._registry.resolve(target_id, self._now())

    async def prepare_for_model(
        self,
        request: PrepareForModelRequest,
        *,
        tenant_id: str,
    ) -> GateOutcome:
        detection = detect_media(request.content)
        target_id = request.target.registry_id
        resolution = self.resolve_capability(target_id)
        if resolution.state is CapabilityState.UNKNOWN:
            return self._blocked(request, "capability_unknown", "Target capability is unknown.")
        if resolution.state is CapabilityState.STALE:
            return self._blocked(request, "capability_stale", "Target capability is stale.")
        if resolution.capability is None:
            return self._blocked(request, "capability_unknown", "Target capability is unknown.")

        if resolution.state is CapabilityState.VISION and detection.media_count:
            if not resolution.capability.supports_all(detection.modalities):
                return self._blocked(
                    request,
                    "unsupported_media_modality",
                    "Target does not support every requested media modality.",
                )
            if (
                detection.modalities == frozenset({"pdf"})
                and resolution.capability.pdf_passthrough_verified
            ):
                try:
                    normalized_vision_content = await self._normalize_vision_content(
                        request.content,
                        tenant_id=tenant_id,
                    )
                except GateFailureError as failure:
                    return self._blocked(request, failure.code, failure.safe_message)
                return self._ready(
                    request,
                    content=normalized_vision_content,
                    capability=resolution.state,
                    action="passthrough",
                    sanitized_text=self._join_text(request.content),
                    original_image_removed=False,
                )

        if detection.media_count:
            try:
                converted = await self.extract_context(
                    request.content,
                    conversion_profile=request.conversion_profile,
                    tenant_id=tenant_id,
                )
            except GateFailureError as failure:
                return self._blocked(request, failure.code, failure.safe_message)
            except Exception:
                return self._blocked(
                    request,
                    "preprocessing_failed",
                    "Media preprocessing failed safely.",
                )
            return self._ready(
                request,
                content=(TextPart(text=converted.structured_context),),
                capability=CapabilityState.NON_VISION,
                action="converted",
                sanitized_text=converted.structured_context,
                original_image_removed=True,
            )

        text = self._join_text(request.content)
        return self._ready(
            request,
            content=tuple(request.content),
            capability=resolution.state,
            action="passthrough",
            sanitized_text=text,
            original_image_removed=True,
        )

    async def _normalize_vision_content(
        self,
        content: list[ContentPart],
        *,
        tenant_id: str,
    ) -> tuple[ContentPart, ...]:
        normalized: list[ContentPart] = []
        for part in content:
            if not isinstance(part, MediaPart):
                normalized.append(part)
                continue
            try:
                acquired = await self._acquirer.acquire(part, tenant_id=tenant_id)
            except Exception:
                raise GateFailureError(
                    "media_acquisition_failed",
                    "Media could not be acquired safely.",
                ) from None
            normalized.append(
                MediaPart(
                    media_type=part.media_type,
                    source=Base64Source(
                        data=base64.b64encode(acquired.data).decode("ascii"),
                    ),
                    declared_mime=acquired.mime_type,
                )
            )
        return tuple(normalized)

    async def extract_context(
        self,
        content: list[ContentPart],
        *,
        conversion_profile: ConversionProfile,
        tenant_id: str,
    ) -> ConvertedContext:
        (context,) = await self.extract_contexts(
            [(content, conversion_profile)], tenant_id=tenant_id
        )
        return context

    async def extract_contexts(
        self,
        messages: Sequence[tuple[Sequence[ContentPart], ConversionProfile]],
        *,
        tenant_id: str,
    ) -> list[ConvertedContext]:
        """Convert the media of several messages, a few items at a time.

        A failure, a departed caller or a cancellation starts nothing new, but calls already
        sent run to their end: cutting one off would leave its cost unsettled.
        """
        if self.analysis_profile is None:
            raise GateFailureError(
                "conversion_failed", "No unambiguous analysis route is configured."
            )
        jobs: list[tuple[MediaPart, int, ConversionProfile]] = []
        for content, profile in messages:
            parts = [part for part in content if isinstance(part, MediaPart)]
            if not parts:
                raise GateFailureError("media_required", "At least one media item is required.")
            jobs.extend((part, number, profile) for number, part in enumerate(parts, start=1))

        waiting = iter(enumerate(jobs))
        converted: dict[int, _ConvertedMedia] = {}
        failures: dict[int, Exception] = {}
        gone = caller_gone.get()
        cancelled = False

        def abandoned() -> bool:
            return cancelled or (gone is not None and gone.is_set())

        def stopped() -> bool:
            return bool(failures) or abandoned()

        async def work() -> None:
            while not stopped():
                position, job = next(waiting, (None, None))
                if position is None or job is None:
                    return
                part, number, profile = job
                current_media_position.set(position)
                try:
                    converted[position] = await self._convert_media(
                        part, number, profile, tenant_id=tenant_id, stopped=stopped
                    )
                except _ConversionStoppedError:
                    return
                except Exception as failure:
                    failures[position] = failure

        workers = [asyncio.create_task(work()) for _ in range(min(self.parallel_media, len(jobs)))]
        for worker in workers:
            _conversions.add(worker)
            worker.add_done_callback(_conversions.discard)
        try:
            await asyncio.shield(asyncio.gather(*workers))
        except asyncio.CancelledError:
            cancelled = True
            raise
        if failures:
            raise failures[min(failures)]
        if jobs and abandoned():
            raise GateFailureError("caller_disconnected", "The caller disconnected.")

        results = iter([converted[position] for position in range(len(jobs))])
        return [
            self._joined_context(
                content, [next(results) for part in content if isinstance(part, MediaPart)]
            )
            for content, _ in messages
        ]

    async def _convert_media(
        self,
        part: MediaPart,
        media_index: int,
        conversion_profile: ConversionProfile,
        *,
        tenant_id: str,
        stopped: Callable[[], bool],
    ) -> _ConvertedMedia:
        try:
            acquired = await self._acquirer.acquire(part, tenant_id=tenant_id)
        except Exception:
            raise GateFailureError(
                "media_acquisition_failed",
                "Media could not be acquired safely.",
            ) from None
        forbidden_locators = list(acquired.forbidden_locators)
        if acquired.filename:
            forbidden_locators.append(acquired.filename)

        try:
            workspace = self._workspace_factory()
        except Exception:
            raise GateFailureError(
                "workspace_failed",
                "Temporary media workspace could not be created.",
            ) from None
        processing_failure: GateFailureError | _ConversionStoppedError | None = None
        media_ocr_sections: list[str] = []
        media_description_sections: list[str] = []
        media_converted_sections: list[str] = []
        extension = ".pdf" if acquired.media_type == "pdf" else ".img"
        try:
            workspace.write_bytes(f"media-{media_index}{extension}", acquired.data)
            backend_pages = await self._backend_pages(acquired.data, acquired.media_type)
            for page in backend_pages:
                if acquired.media_type == "pdf":
                    workspace.write_bytes(
                        f"media-{media_index}-{page.filename}",
                        page.data,
                    )
                if stopped():
                    raise _ConversionStoppedError
                ocr_result = await self._ocr_backend.extract(
                    data=page.data,
                    mime_type=page.mime_type,
                    filename=page.filename if acquired.media_type == "pdf" else None,
                )
                if ocr_result.status is BackendStatus.FAILURE:
                    raise GateFailureError("ocr_failed", "OCR conversion failed.")
                describe = (
                    conversion_profile == "generic" and self.analysis_profile == "generic"
                )
                ocr_text = ocr_result.text or ""
                if ocr_result.status is BackendStatus.NO_TEXT:
                    ocr_text = ""
                    if not describe:
                        raise GateFailureError(
                            "recognition_insufficient",
                            "Screenshot recognition was insufficient.",
                        )
                elif not ocr_text:
                    ocr_text = "No text detected."

                page_label = (
                    f"Media {media_index} page {page.page_number}"
                    if acquired.media_type == "pdf"
                    else f"Media {media_index}"
                )
                if ocr_text:
                    media_ocr_sections.append(ocr_text)
                    media_converted_sections.append(f"[{page_label} OCR]\n{ocr_text}")
                if describe:
                    if stopped():
                        raise _ConversionStoppedError
                    vision_result = await self._vision_backend.describe(
                        data=page.data,
                        mime_type=page.mime_type,
                        profile=conversion_profile,
                    )
                    if vision_result.status is BackendStatus.FAILURE:
                        raise GateFailureError(
                            "vision_failed", "Visual analysis failed safely."
                        )
                    description = (vision_result.description or "").strip()
                    if description:
                        media_description_sections.append(description)
                        media_converted_sections.append(
                            f"[{page_label} Vision]\n{description}"
                        )
                    elif not ocr_text:
                        raise GateFailureError(
                            "recognition_insufficient",
                            "Neither text nor a description was obtained.",
                        )
        except (GateFailureError, _ConversionStoppedError) as failure:
            processing_failure = failure
        except Exception:
            processing_failure = GateFailureError(
                "conversion_failed",
                "Media conversion failed safely.",
            )
        except BaseException:
            with suppress(CleanupError):
                workspace.cleanup()
            raise
        try:
            workspace.cleanup()
        except CleanupError:
            raise GateFailureError(
                "cleanup_failed",
                "Temporary media cleanup could not be verified.",
            ) from None
        if processing_failure is not None:
            raise processing_failure
        return _ConvertedMedia(
            media_type=acquired.media_type,  # type: ignore[arg-type]
            ocr_sections=media_ocr_sections,
            description_sections=media_description_sections,
            converted_sections=media_converted_sections,
            forbidden_locators=forbidden_locators,
        )

    def _joined_context(
        self, content: Sequence[ContentPart], media: list[_ConvertedMedia]
    ) -> ConvertedContext:
        text = self._join_text(content)
        ocr_sections = [section for item in media for section in item.ocr_sections]
        description_sections = [section for item in media for section in item.description_sections]
        converted_sections = [text] if text else []
        converted_sections += [section for item in media for section in item.converted_sections]
        forbidden_locators = [locator for item in media for locator in item.forbidden_locators]
        try:
            return ConvertedContext(
                ocr_text=(
                    self._sanitizer(
                        "\n".join(ocr_sections),
                        forbidden_locators=forbidden_locators,
                        max_length=200_000,
                    )
                    if ocr_sections
                    else ""
                ),
                visual_description=(
                    self._sanitizer(
                        "\n".join(description_sections),
                        forbidden_locators=forbidden_locators,
                        max_length=200_000,
                    )
                    if description_sections
                    else ""
                ),
                structured_context=self._sanitizer(
                    "\n\n".join(converted_sections),
                    forbidden_locators=forbidden_locators,
                    max_length=200_000,
                ),
                media_modalities=tuple(item.media_type for item in media),
            )
        except Exception:
            raise GateFailureError(
                "sanitization_failed",
                "Converted text could not be sanitized.",
            ) from None

    async def _backend_pages(
        self,
        data: bytes,
        media_type: str,
    ) -> tuple[RenderedPdfPage, ...]:
        if media_type != "pdf":
            return (
                RenderedPdfPage(
                    page_number=1,
                    data=data,
                    mime_type="image/png"
                    if data.startswith(b"\x89PNG\r\n\x1a\n")
                    else "image/jpeg"
                    if data.startswith(b"\xff\xd8\xff")
                    else "image/webp",
                    filename="image",
                ),
            )
        try:
            rendered = await asyncio.to_thread(self._pdf_renderer.render, data)
        except PdfRenderingError:
            raise GateFailureError(
                "pdf_render_failed",
                "PDF pages could not be rendered safely.",
            ) from None
        except Exception:
            raise GateFailureError(
                "pdf_render_failed",
                "PDF pages could not be rendered safely.",
            ) from None
        if not rendered:
            raise GateFailureError(
                "pdf_render_failed",
                "PDF pages could not be rendered safely.",
            )
        return rendered

    def _ready(
        self,
        request: PrepareForModelRequest,
        *,
        content: tuple[ContentPart, ...],
        capability: CapabilityState,
        action: Literal["passthrough", "converted"],
        sanitized_text: str,
        original_image_removed: bool,
    ) -> GateOutcome:
        input_digest = _canonical_digest(request.model_dump(mode="json"))
        output_digest = digest_content(content)
        binding = ReceiptBinding(
            target_id=request.target.registry_id,
            capability=capability.value,
            input_digest=input_digest,
            output_digest=output_digest,
            action=action,
        )
        receipt = self._receipt_signer.sign(binding)
        detection = detect_media(request.content)
        return GateOutcome(
            public=PrepareForModelResult(
                action=action,
                target_model=request.target.registry_id,
                contains_media=detection.media_count > 0,
                contains_image=detection.contains_image,
                contains_pdf=detection.contains_pdf,
                target_supports_vision=capability is CapabilityState.VISION,
                sanitized_text=sanitized_text,
                original_image_removed=original_image_removed,
                error=None,
            ),
            prepared=DownstreamPayload(
                target_id=request.target.registry_id,
                capability=capability.value,
                action=action,
                content=content,
                input_digest=input_digest,
                output_digest=output_digest,
                receipt=receipt,
            ),
        )

    def _blocked(self, request: PrepareForModelRequest, code: str, message: str) -> GateOutcome:
        detection = detect_media(request.content)
        return GateOutcome(
            public=PrepareForModelResult(
                action="blocked",
                target_model=request.target.registry_id,
                contains_media=detection.media_count > 0,
                contains_image=detection.contains_image,
                contains_pdf=detection.contains_pdf,
                target_supports_vision=None,
                sanitized_text=None,
                original_image_removed=False,
                error=SafeError(code=code, message=message),
            ),
            prepared=None,
        )

    @staticmethod
    def _join_text(content: Sequence[ContentPart]) -> str:
        return "\n".join(part.text for part in content if isinstance(part, TextPart)).strip()
