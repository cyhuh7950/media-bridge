"""Typed OCR, Vision, and text-analysis backend adapters."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import os
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from enum import StrEnum
from io import BytesIO
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageOps
from PIL.JpegImagePlugin import JpegImageFile

from media_bridge.acquisition import OPEN_IMAGE_SLOTS


class BackendStatus(StrEnum):
    SUCCESS = "success"
    NO_TEXT = "no_text"
    FAILURE = "failure"


@dataclass(frozen=True, slots=True)
class ProviderEvidence:
    http_status: int | None
    request_digest: str | None
    response_digest: str | None
    metrics: dict[str, int]
    expected_metrics: tuple[str, ...]

    @property
    def usage_status(self) -> str:
        if not self.metrics:
            return "UNKNOWN"
        if any(metric not in self.metrics for metric in self.expected_metrics):
            return "PARTIAL"
        return "MEASURED"


def _id_digest(value: object) -> str | None:
    if not isinstance(value, str) or not value or len(value) > 1024:
        return None
    return hashlib.sha256(value.encode()).hexdigest()


def _provider_evidence(
    response: httpx.Response | None, payload: object, metric_names: dict[str, str]
) -> ProviderEvidence:
    body = payload if isinstance(payload, dict) else {}
    usage = body.get("usage")
    usage = usage if isinstance(usage, dict) else {}
    metrics: dict[str, int] = {}
    for source, name in metric_names.items():
        value = usage.get(source)
        if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 2**63 - 1:
            metrics[name] = value
    request_id = None if response is None else (
        response.headers.get("x-request-id") or response.headers.get("request-id")
    )
    return ProviderEvidence(
        http_status=response.status_code if response is not None else None,
        request_digest=_id_digest(request_id),
        response_digest=_id_digest(body.get("id")),
        metrics=metrics,
        expected_metrics=tuple(metric_names.values()),
    )


_VISION_MAX_SIDE = 2048
# Base64 adds a third, and Anthropic accepts at most 10 MB encoded.
_VISION_MAX_BYTES = 7 * 1024 * 1024
_OCR_METRICS = {"pages": "pages"}
_VISION_METRICS = {"prompt_tokens": "input_tokens", "completion_tokens": "output_tokens"}
vision_output_limit: ContextVar[int | None] = ContextVar("vision_output_limit", default=None)


@dataclass(frozen=True, slots=True)
class OcrResult:
    status: BackendStatus
    text: str | None = None
    error_code: str | None = None
    evidence: ProviderEvidence | None = None


@dataclass(frozen=True, slots=True)
class VisionResult:
    status: BackendStatus
    description: str | None = None
    error_code: str | None = None
    evidence: ProviderEvidence | None = None


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    status: BackendStatus
    analysis: str | None = None
    error_code: str | None = None


class OcrBackend(Protocol):
    async def extract(
        self,
        *,
        data: bytes,
        mime_type: str,
        filename: str | None,
    ) -> OcrResult: ...


class VisionBackend(Protocol):
    async def describe(
        self,
        *,
        data: bytes,
        mime_type: str,
        profile: str,
    ) -> VisionResult: ...


class AnalysisBackend(Protocol):
    async def analyze(self, *, context: str, user_request: str) -> AnalysisResult: ...


class SecretConfigurationError(RuntimeError):
    """Raised without exposing secret values or arbitrary environment content."""


def load_secret(value_env: str, file_env: str | None = None) -> str:
    """Load exactly one named environment secret or named Secret-file reference."""

    value = os.environ.get(value_env, "").strip()
    if value:
        return value
    secret_file_name = file_env or f"{value_env}_FILE"
    configured_path = os.environ.get(secret_file_name, "").strip()
    if not configured_path:
        raise SecretConfigurationError(f"required secret {value_env} is not configured")
    path = Path(configured_path)
    try:
        if not path.is_file() or path.stat().st_size > 16_384:
            raise SecretConfigurationError(f"secret file for {value_env} is invalid")
        file_value = path.read_text(encoding="utf-8").strip()
    except OSError as error:
        raise SecretConfigurationError(f"secret file for {value_env} is unavailable") from error
    if not file_value:
        raise SecretConfigurationError(f"secret file for {value_env} is empty")
    return file_value


def _load_backend_secret(
    credential_loader: Callable[[], str] | None,
    value_env: str | None,
    file_env: str | None,
) -> str:
    if credential_loader is not None:
        return credential_loader()
    if value_env is None:
        raise SecretConfigurationError("provider credential is not configured")
    return load_secret(value_env, file_env)


# The key comes from the database, so this also covers reconnecting to one that vanished.
CREDENTIAL_WAIT_SECONDS = 15.0


async def read_credential(loader: Callable[[], str]) -> str:
    """Read a key without holding up other requests, and not for ever."""

    try:
        async with asyncio.timeout(CREDENTIAL_WAIT_SECONDS):
            return await asyncio.to_thread(loader)
    except (SecretConfigurationError, ValueError):
        raise
    except Exception as error:
        # A failure here is known to come before sending, so accounting can release its hold.
        logging.getLogger(__name__).warning(
            "provider_credential_unavailable error=%s", type(error).__name__
        )
        raise SecretConfigurationError("provider credential is unavailable") from error


def _validate_endpoint(endpoint: str) -> None:
    parsed = urlsplit(endpoint)
    if (
        parsed.scheme != "https"
        or parsed.hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("backend endpoint must be a credential-free HTTPS URL")


def _failure_code(response: httpx.Response, payload: object = None) -> str:
    if response.status_code in {401, 403}:
        return "authentication"
    if response.status_code == 429:
        error = payload.get("error") if isinstance(payload, dict) else None
        code = error.get("code") if isinstance(error, dict) else None
        # Only retain recognized machine-readable billing codes; never retain arbitrary
        # provider error text or unknown values in an operational ledger.
        if isinstance(code, str) and code in {
            "credit_balance_exhausted",
            "insufficient_quota",
            "organization_spend_limit_exceeded",
            "project_spend_limit_exceeded",
            "api_key_spend_limit_exceeded",
            "organization_usage_limit_exceeded",
        }:
            return code
        return "rate_limit"
    return "upstream_http"


def _outgoing_image(data: bytes) -> tuple[bytes, str]:
    """Rebuild an image from its pixels, so location and other metadata stay behind.

    Raises when the image cannot be read: the original must never be sent instead.
    """

    with OPEN_IMAGE_SLOTS:
        return _rebuilt_image(data)


def _rebuilt_image(data: bytes) -> tuple[bytes, str]:
    with _open_image(data) as image:
        if max(image.size) <= _VISION_MAX_SIDE:
            cleaned, mime_type = _without_metadata(image)
            if len(cleaned) <= _VISION_MAX_BYTES:
                return cleaned, mime_type
        # Providers scale large photos down anyway, and bill the extra pixels.
        profile = image.info.get("icc_profile") if image.mode in {"RGB", "RGBA", "P"} else None
        image.thumbnail((_VISION_MAX_SIDE, _VISION_MAX_SIDE))
        # Re-encoding drops the orientation tag, so apply it to the pixels first.
        upright = ImageOps.exif_transpose(image).convert("RGBA")
    flat = Image.new("RGB", upright.size, "white")
    flat.paste(upright, mask=upright.getchannel("A"))
    output = BytesIO()
    flat.save(output, format="JPEG", quality=90, icc_profile=profile)
    return output.getvalue(), "image/jpeg"


def image_without_metadata(data: bytes) -> tuple[bytes, str]:
    """Clean an image at full size, so small text stays readable."""

    try:
        with OPEN_IMAGE_SLOTS, _open_image(data) as image:
            return _without_metadata(image)
    except Exception as error:  # Damaged files raise many different error types.
        raise ValueError("image cannot be read") from error


def _open_image(data: bytes) -> Image.Image:
    image = Image.open(BytesIO(data))
    if image.format not in {"JPEG", "MPO", "PNG", "WEBP"}:
        raise ValueError("unsupported image format")
    return image


def _without_metadata(image: Image.Image) -> tuple[bytes, str]:
    # The colour profile and transparency affect how the picture looks. Nothing else is kept.
    options: dict[str, Any] = {"icc_profile": image.info.get("icc_profile")}
    image_format = image.format or ""
    if isinstance(image, JpegImageFile):
        # Phone photos holding several pictures (MPO) are sent as the main picture only.
        image_format = "JPEG"
        # The photo's own compression tables and full colour detail avoid a visible quality loss.
        options["qtables"] = image.quantization
        options["subsampling"] = 0
    elif image_format == "WEBP":
        # Fast settings: the pixels are the same, and the defaults take half a minute.
        options |= {"lossless": True, "quality": 0, "method": 0}
    elif image_format == "PNG":
        options["compress_level"] = 3
    upright = ImageOps.exif_transpose(image)
    transparency = upright.info.get("transparency")
    # Pillow writes some of these entries, such as comments, back into the new file.
    upright.info = {} if transparency is None else {"transparency": transparency}
    output = BytesIO()
    upright.save(output, format=image_format, **options)
    return output.getvalue(), f"image/{image_format.lower()}"


def _chat_content(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return None
    message = choices[0].get("message")
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    if not isinstance(content, str):
        return None
    stripped = content.strip()
    return stripped or None


def anthropic_text(payload: object) -> str | None:
    if not isinstance(payload, dict) or not isinstance(payload.get("content"), list):
        return None
    texts = [
        block["text"].strip()
        for block in payload["content"]
        if isinstance(block, dict)
        and block.get("type") == "text"
        and isinstance(block.get("text"), str)
        and block["text"].strip()
    ]
    result = "\n".join(texts)
    return result or None


class UpstageOcrBackend:
    """OCR adapter; Solar is not involved in this conversion stage."""

    def __init__(
        self,
        *,
        endpoint: str,
        api_key_env: str | None = "UPSTAGE_API_KEY",
        api_key_file_env: str | None = None,
        credential_loader: Callable[[], str] | None = None,
        client: httpx.AsyncClient,
    ) -> None:
        _validate_endpoint(endpoint)
        self._endpoint = endpoint
        self._api_key_env = api_key_env
        self._api_key_file_env = api_key_file_env
        self._credential_loader = credential_loader
        self._client = client

    async def extract(
        self,
        *,
        data: bytes,
        mime_type: str,
        filename: str | None,
    ) -> OcrResult:
        try:
            secret = await read_credential(
                lambda: _load_backend_secret(
                    self._credential_loader, self._api_key_env, self._api_key_file_env
                )
            )
        except (SecretConfigurationError, ValueError):
            return OcrResult(BackendStatus.FAILURE, error_code="configuration")
        if mime_type.startswith("image/"):
            try:
                data, mime_type = await asyncio.to_thread(image_without_metadata, data)
            except ValueError:
                return OcrResult(BackendStatus.FAILURE, error_code="invalid_image")
        try:
            response = await self._client.post(
                self._endpoint,
                headers={"Authorization": f"Bearer {secret}"},
                files={"document": (filename or "media", data, mime_type)},
                data={
                    "ocr": "force",
                    "model": "document-parse",
                    "output_formats": '["markdown"]',
                },
            )
        except httpx.TimeoutException:
            return OcrResult(BackendStatus.FAILURE, error_code="timeout",
                             evidence=_provider_evidence(None, None, _OCR_METRICS))
        except httpx.RequestError:
            return OcrResult(BackendStatus.FAILURE, error_code="transport",
                             evidence=_provider_evidence(None, None, _OCR_METRICS))
        try:
            payload = response.json()
        except ValueError:
            payload = None
        evidence = _provider_evidence(response, payload, _OCR_METRICS)
        if response.status_code >= 400:
            return OcrResult(
                BackendStatus.FAILURE, error_code=_failure_code(response), evidence=evidence
            )
        text = self._ocr_text(payload)
        if text is None:
            if isinstance(payload, dict) and payload.get("text") == "  ":
                return OcrResult(BackendStatus.NO_TEXT, evidence=evidence)
            return OcrResult(
                BackendStatus.FAILURE, error_code="invalid_response", evidence=evidence
            )
        if not text:
            return OcrResult(BackendStatus.NO_TEXT, evidence=evidence)
        return OcrResult(BackendStatus.SUCCESS, text=text, evidence=evidence)

    @staticmethod
    def _ocr_text(payload: object) -> str | None:
        if not isinstance(payload, dict):
            return None
        direct = payload.get("text")
        if isinstance(direct, str):
            return direct.strip()
        pages = payload.get("pages")
        if isinstance(pages, list):
            texts = [
                str(page["text"]).strip()
                for page in pages
                if isinstance(page, dict) and isinstance(page.get("text"), str)
            ]
            text = "\n".join(text for text in texts if text)
            if text:
                return text
        content = payload.get("content")
        if isinstance(content, dict):
            for field in ("markdown", "text"):
                value = content.get(field)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            # The requested format is present but blank: the image has no text.
            if isinstance(content.get("markdown"), str):
                return ""
        if isinstance(content, str) and content.strip():
            return content.strip()
        return None


class OpenAICompatibleVisionBackend:
    """Vision-description adapter using an OpenAI-compatible chat endpoint."""

    _metrics = _VISION_METRICS

    def __init__(
        self,
        *,
        endpoint: str,
        model: str,
        api_key_env: str | None,
        api_key_file_env: str | None = None,
        credential_loader: Callable[[], str] | None = None,
        client: httpx.AsyncClient,
    ) -> None:
        _validate_endpoint(endpoint)
        self._endpoint = endpoint
        self._model = model
        self._api_key_env = api_key_env
        self._api_key_file_env = api_key_file_env
        self._credential_loader = credential_loader
        self._client = client

    async def describe(
        self,
        *,
        data: bytes,
        mime_type: str,
        profile: str,
    ) -> VisionResult:
        if mime_type not in {"image/png", "image/jpeg", "image/webp"}:
            return VisionResult(BackendStatus.FAILURE, error_code="unsupported_media")
        try:
            secret = await read_credential(
                lambda: _load_backend_secret(
                    self._credential_loader, self._api_key_env, self._api_key_file_env
                )
            )
        except (SecretConfigurationError, ValueError):
            return VisionResult(BackendStatus.FAILURE, error_code="configuration")
        try:
            data, mime_type = await asyncio.to_thread(_outgoing_image, data)
        except Exception:  # Damaged files raise many different error types.
            return VisionResult(BackendStatus.FAILURE, error_code="invalid_image")
        encoded = base64.b64encode(data).decode("ascii")
        prompt = (
            "Describe visible information for a text-only model. "
            f"Use the {profile} profile and do not reproduce binary data. "
            "Text is extracted separately, so focus on the scene, objects, "
            "layout and charts, in at most 200 words."
        )
        try:
            response = await self._client.post(
                self._endpoint,
                headers=self._headers(secret),
                json=self._payload(prompt, mime_type, encoded, vision_output_limit.get()),
            )
        except httpx.TimeoutException:
            return VisionResult(BackendStatus.FAILURE, error_code="timeout",
                                evidence=_provider_evidence(None, None, self._metrics))
        except httpx.RequestError:
            return VisionResult(BackendStatus.FAILURE, error_code="transport",
                                evidence=_provider_evidence(None, None, self._metrics))
        try:
            body = response.json()
        except ValueError:
            body = None
        evidence = _provider_evidence(response, body, self._metrics)
        if response.status_code >= 400:
            return VisionResult(
                BackendStatus.FAILURE, error_code=_failure_code(response, body), evidence=evidence
            )
        description, error_code = self._description(body)
        if description is None:
            return VisionResult(BackendStatus.FAILURE, error_code=error_code, evidence=evidence)
        return VisionResult(BackendStatus.SUCCESS, description=description, evidence=evidence)

    def _headers(self, secret: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {secret}"}

    def _payload(
        self, prompt: str, mime_type: str, encoded: str, limit: int | None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{encoded}",
                                "detail": "high",
                            },
                        },
                    ],
                }
            ],
        }
        # Other OpenAI-compatible servers and models may reject these options.
        if urlsplit(self._endpoint).hostname == "api.openai.com":
            payload["store"] = False
            if self._model.startswith("gpt-6-luna"):
                # Reasoning is on by default and would use up the output limit.
                payload["reasoning_effort"] = "none"
        if limit is not None:
            payload["max_completion_tokens"] = limit
        return payload

    def _description(self, body: object) -> tuple[str | None, str]:
        return _chat_content(body), "invalid_response"


class AnthropicVisionBackend(OpenAICompatibleVisionBackend):
    """Vision-description adapter using the Anthropic Messages API."""

    _metrics = {"input_tokens": "input_tokens", "output_tokens": "output_tokens"}

    def _headers(self, secret: str) -> dict[str, str]:
        return {"x-api-key": secret, "anthropic-version": "2023-06-01"}

    def _payload(
        self, prompt: str, mime_type: str, encoded: str, limit: int | None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._model,
            "max_tokens": limit or 1024,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": mime_type,
                                "data": encoded,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        }
        # Thinking is on by default and would use up the output limit.
        # Several other models reject the option.
        if self._model == "claude-haiku-5-5":
            payload["thinking"] = {"type": "disabled"}
        return payload

    def _description(self, body: object) -> tuple[str | None, str]:
        if isinstance(body, dict) and body.get("stop_reason") == "refusal":
            return None, "refusal"
        return anthropic_text(body), "invalid_response"


async def post_model(
    client: httpx.AsyncClient,
    endpoint: str,
    *,
    headers: dict[str, str],
    payload: dict[str, Any],
    read_timeout_seconds: int | None,
) -> httpx.Response:
    if read_timeout_seconds is None:
        return await client.post(endpoint, headers=headers, json=payload)
    current = client.timeout
    timeout = httpx.Timeout(
        connect=current.connect, read=read_timeout_seconds,
        write=current.write, pool=current.pool,
    )
    async with asyncio.timeout(read_timeout_seconds):
        return await client.post(endpoint, headers=headers, json=payload, timeout=timeout)


class SolarAnalysisBackend:
    """Solar text analysis, interchangeable with any AnalysisBackend."""

    def __init__(
        self,
        *,
        endpoint: str,
        model: str,
        api_key_env: str | None = "SOLAR_API_KEY",
        api_key_file_env: str | None = None,
        credential_loader: Callable[[], str] | None = None,
        client: httpx.AsyncClient,
        read_timeout_seconds: int | None = None,
    ) -> None:
        _validate_endpoint(endpoint)
        self._endpoint = endpoint
        self._model = model
        self._api_key_env = api_key_env
        self._api_key_file_env = api_key_file_env
        self._credential_loader = credential_loader
        self._client = client
        self._read_timeout_seconds = read_timeout_seconds

    async def analyze(self, *, context: str, user_request: str) -> AnalysisResult:
        try:
            secret = await read_credential(
                lambda: _load_backend_secret(
                    self._credential_loader, self._api_key_env, self._api_key_file_env
                )
            )
        except (SecretConfigurationError, ValueError):
            return AnalysisResult(BackendStatus.FAILURE, error_code="configuration")
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": "Analyze only the supplied text context."},
                {"role": "user", "content": f"{user_request}\n\n{context}"},
            ],
        }
        try:
            response = await post_model(
                self._client,
                self._endpoint,
                headers={"Authorization": f"Bearer {secret}"},
                payload=payload,
                read_timeout_seconds=self._read_timeout_seconds,
            )
        except (TimeoutError, httpx.TimeoutException):
            return AnalysisResult(BackendStatus.FAILURE, error_code="timeout")
        except httpx.RequestError:
            return AnalysisResult(BackendStatus.FAILURE, error_code="transport")
        if response.status_code >= 400:
            return AnalysisResult(BackendStatus.FAILURE, error_code=_failure_code(response))
        try:
            analysis = _chat_content(response.json())
        except ValueError:
            analysis = None
        if analysis is None:
            return AnalysisResult(BackendStatus.FAILURE, error_code="invalid_response")
        return AnalysisResult(BackendStatus.SUCCESS, analysis=analysis)
