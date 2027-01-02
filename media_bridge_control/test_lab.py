"""Memory-only Control Plane orchestration for preview and opt-in test calls."""

from __future__ import annotations

import asyncio
import base64
import binascii
import logging
import threading
import time
from collections import deque
from collections.abc import Sequence
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
from sqlalchemy import select

from media_bridge.audio_cleaner import CLEAN_MIME, AudioCleaner, AudioCleanerError
from media_bridge.audio_input import audio_format
from media_bridge.backends import BackendStatus, image_without_metadata
from media_bridge.speech import AUDIO_EXTENSIONS, SpeechToTextBackend, is_speech_engine
from media_bridge_control.db import Database
from media_bridge_control.gateway_client import GatewayClient, GatewayClientError
from media_bridge_control.models import Provider, RoutingProfile
from media_bridge_control.provider_catalog import ProviderCatalogError, get_provider_catalog_entry
from media_bridge_control.schemas import SecretReference, TestLabPreviewRequest, TestLabRunRequest
from media_bridge_control.secrets import GatewaySecretResolver, SecretResolutionError
from media_bridge_control.security import SecurityContext

logger = logging.getLogger(__name__)

_AUDIO_CLEANING_SECONDS = 30.0


class TestLabError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class AdminActionRateLimiter:
    def __init__(
        self,
        *,
        capacity: int = 10,
        window_seconds: float = 60.0,
        max_keys: int = 10_000,
        monotonic: Any = time.monotonic,
    ) -> None:
        if min(capacity, window_seconds, max_keys) <= 0:
            raise ValueError("Admin action rate limits must be positive")
        self._capacity = capacity
        self._window = window_seconds
        self._max_keys = max_keys
        self._monotonic = monotonic
        self._entries: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = float(self._monotonic())
        with self._lock:
            if key not in self._entries and len(self._entries) >= self._max_keys:
                oldest = min(self._entries, key=lambda item: self._entries[item][0])
                del self._entries[oldest]
            values = self._entries.setdefault(key, deque())
            while values and values[0] <= now - self._window:
                values.popleft()
            if len(values) >= self._capacity:
                return False
            values.append(now)
            return True


class TestLabService:
    def __init__(
        self,
        *,
        gateway_client: GatewayClient,
        database: Database,
        security: SecurityContext,
        secret_resolver: GatewaySecretResolver,
        audio_cleaner_url: str | None = None,
    ) -> None:
        self._gateway = gateway_client
        self._database = database
        self._security = security
        self._secret_resolver = secret_resolver
        self._audio_cleaner_url = audio_cleaner_url

    async def preview(self, request: TestLabPreviewRequest) -> dict[str, object]:
        data = self._decode(request.media_base64)
        profile_id = request.routing_profile_id or self._default_profile_id()
        try:
            profile, analysis, llm = self._providers(profile_id, request.media_type)
            analysis_key = self._provider_key(analysis)
            llm_key = self._provider_key(llm)
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(60), follow_redirects=False, trust_env=False
            ) as client:
                extracted = await self._extract(client, analysis, analysis_key, data, request)
                forwarded = (
                    f"{request.user_request.strip()}\n\n"
                    f"[미디어에서 추출한 텍스트]\n{extracted}"
                ).strip()
                answer = await self._answer(
                    client, llm, llm_key, forwarded, request.reasoning_effort
                )
        except (httpx.HTTPError, ValueError, KeyError, SecretResolutionError) as error:
            logger.exception(
                "test lab routed provider call failed",
                extra={"routing_profile_id": str(request.routing_profile_id)},
            )
            raise TestLabError("upstream_or_downstream_failed") from error
        return {
            "ok": True,
            "routingProfile": {"id": str(profile.id), "name": profile.name},
            "extractedText": extracted,
            "forwardedText": forwarded,
            "originalMediaForwarded": False,
            "answer": answer,
        }

    def _default_profile_id(self) -> Any:
        with self._database.session() as session:
            profile = session.scalar(
                select(RoutingProfile).where(RoutingProfile.enabled.is_(True)).order_by(RoutingProfile.name)
            )
            if profile is None:
                raise TestLabError("routing_profile_unavailable")
            return profile.id

    @staticmethod
    def _engine_for(
        media_type: str, candidates: Sequence[Provider | None]
    ) -> Provider | None:
        """Pick the engine that handles what arrived, whatever the order they were saved in."""

        engines = [item for item in candidates if item is not None]
        if media_type == "audio":
            return next(
                (item for item in engines if item.enabled and is_speech_engine(item.capabilities)),
                None,
            )
        readers = [item for item in engines if not is_speech_engine(item.capabilities)]
        # The console saves providers by name, so a photo provider can come first.
        # _extract only speaks the document reader's protocol.
        return next(
            (item for item in readers if item.protocol == "upstage-document-digitization"),
            readers[0] if readers else None,
        )

    def _providers(
        self, profile_id: Any, media_type: str = "image"
    ) -> tuple[RoutingProfile, Provider, Provider]:
        with self._database.session() as session:
            profile = session.get(RoutingProfile, profile_id)
            if profile is None or not profile.enabled:
                raise TestLabError("routing_profile_unavailable")
            candidates = [session.get(Provider, item) for item in profile.analysis_provider_ids]
            analysis = self._engine_for(media_type, candidates)
            if analysis is None and media_type == "audio":
                raise TestLabError("speech_provider_unavailable")
            llm_id = profile.llm_provider_ids[0] if profile.llm_provider_ids else None
            llm = session.get(Provider, llm_id) if llm_id else None
            if analysis is None or llm is None or not analysis.enabled or not llm.enabled:
                raise TestLabError("routing_provider_unavailable")
            return profile, analysis, llm

    def _provider_key(self, provider: Provider) -> str | None:
        if provider.encrypted_api_key:
            return self._security.decrypt_secret(provider.encrypted_api_key)
        if provider.secret_ref_kind == "db" and is_speech_engine(  # noqa: S105
            provider.capabilities
        ):
            # Engines inside a company often need no key.
            return None
        return self._secret_resolver.resolve(
            SecretReference(
                kind=SecretReference.model_validate(
                    {
                        "kind": provider.secret_ref_kind,
                        "identifier": provider.secret_ref_identifier,
                    }
                ).kind,
                identifier=provider.secret_ref_identifier,
            )
        )

    async def _extract(
        self,
        client: httpx.AsyncClient,
        provider: Provider,
        key: str | None,
        data: bytes,
        request: TestLabPreviewRequest,
    ) -> str:
        mime_type = request.declared_mime
        if mime_type.startswith("audio/"):
            return await self._transcribe(client, provider, key, data, mime_type)
        if mime_type.startswith("image/"):
            data, mime_type = await asyncio.to_thread(image_without_metadata, data)
        response = await client.post(
            provider.endpoint,
            headers={"Authorization": f"Bearer {key}"},
            files={"document": (request.filename or "media", data, mime_type)},
            data={
                "ocr": "force",
                "model": provider.model_id or "document-parse",
                "output_formats": '["markdown"]',
            },
        )
        response.raise_for_status()
        body = response.json()
        if isinstance(body, dict) and isinstance(body.get("text"), str):
            return str(body["text"]).strip()
        pages = body.get("pages") if isinstance(body, dict) else None
        if isinstance(pages, list):
            page_text = "\n".join(
                str(page["text"]).strip()
                for page in pages
                if isinstance(page, dict) and isinstance(page.get("text"), str)
            ).strip()
            if page_text:
                return page_text
        content = body.get("content") if isinstance(body, dict) else None
        if isinstance(content, dict):
            for field in ("markdown", "text"):
                value = content.get(field)
                if isinstance(value, str) and value.strip():
                    return value.strip()
        if isinstance(content, str) and content.strip():
            return content.strip()
        raise ValueError("upstream_invalid_response")

    async def _transcribe(
        self,
        client: httpx.AsyncClient,
        provider: Provider,
        key: str | None,
        data: bytes,
        mime_type: str,
    ) -> str:
        """Take the same way as the gateway, so a passing test means the real thing works."""

        form = audio_format(data)
        if form is None or form != AUDIO_EXTENSIONS.get(mime_type):
            raise TestLabError("unsupported_audio")
        if self._audio_cleaner_url is None:
            raise TestLabError("audio_cleaner_unavailable")
        try:
            clean = await AudioCleaner(self._audio_cleaner_url, client).clean(
                data, form, timeout=_AUDIO_CLEANING_SECONDS
            )
        except (AudioCleanerError, ValueError) as error:
            unreadable = isinstance(error, AudioCleanerError) and error.code == "unsupported_audio"
            raise TestLabError(
                "unsupported_audio" if unreadable else "audio_cleaner_unavailable"
            ) from error
        model = provider.model_id
        max_bytes = None
        if provider.catalog_id is not None:
            try:
                entry = get_provider_catalog_entry(provider.catalog_id)
                model = model or entry.default_model_id
                max_bytes = entry.max_audio_bytes
            except ProviderCatalogError:
                pass
        if (
            provider.max_audio_seconds is not None
            and clean.milliseconds > provider.max_audio_seconds * 1000
        ) or (max_bytes is not None and len(clean.data) > max_bytes):
            raise TestLabError("audio_too_long")
        result = await SpeechToTextBackend(
            protocol=provider.protocol or "",
            endpoint=provider.endpoint,
            model=model,
            credential_loader=None if key is None else lambda: key,
            client=client,
        ).transcribe(data=clean.data, mime_type=CLEAN_MIME)
        if result.status is BackendStatus.NO_TEXT:
            raise TestLabError("speech_not_detected")
        if result.status is not BackendStatus.SUCCESS or result.text is None:
            raise TestLabError(f"speech_engine_{result.error_code}")
        return result.text

    async def _answer(
        self, client: httpx.AsyncClient, provider: Provider, key: str | None, prompt: str,
        reasoning_effort: str = "provider_default",
    ) -> str:
        protocol = provider.protocol or "openai-chat-completions"
        if protocol == "openai-responses":
            payload: dict[str, Any] = {
                "model": provider.model_id or "auto",
                "input": prompt,
                "stream": False,
            }
        else:
            payload = {
                "model": provider.model_id or "auto",
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            }
        if reasoning_effort != "provider_default":
            payload["reasoning_effort"] = reasoning_effort
        response = await client.post(
            self._llm_endpoint(provider.endpoint, protocol),
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
        )
        response.raise_for_status()
        body = response.json()
        if protocol == "openai-responses":
            answer = "\n".join(
                str(part.get("text", "")).strip()
                for item in body.get("output", [])
                if isinstance(item, dict)
                for part in item.get("content", [])
                if isinstance(part, dict) and part.get("type") == "output_text"
            ).strip()
        else:
            answer = str(body["choices"][0]["message"]["content"]).strip()
        if not answer:
            raise ValueError("downstream_empty_response")
        return answer

    @staticmethod
    def _llm_endpoint(endpoint: str, protocol: str) -> str:
        """Accept catalog base URLs as well as fully-qualified API endpoints."""
        suffix = "/responses" if protocol == "openai-responses" else "/chat/completions"
        parsed = urlsplit(endpoint.rstrip("/"))
        if parsed.path.endswith(suffix):
            return endpoint
        return urlunsplit(parsed._replace(path=f"{parsed.path}{suffix}"))

    async def run(self, request: TestLabRunRequest) -> dict[str, object]:
        if request.gateway_url is None or request.api_key is None:
            raise TestLabError("downstream_credentials_required")
        # Use the OpenAI-compatible ``auto`` model for the UI's unspecified
        # choice. The target Gateway resolves it against its own active
        # snapshot; Control must not guess from its local model catalog.
        target_model = request.target_model or "auto"
        data = self._decode(request.media_base64)
        asset_id: str | None = None
        primary_error: TestLabError | None = None
        result: dict[str, object] | None = None
        try:
            asset_id = await self._gateway.upload(
                base_url=request.gateway_url,
                credential=request.api_key,
                data=data,
                filename=request.filename,
                declared_mime=request.declared_mime,
            )
            result = await self._gateway.responses(
                base_url=request.gateway_url,
                credential=request.api_key,
                payload=self._responses_payload(request, asset_id, target_model),
            )
        except GatewayClientError as error:
            primary_error = TestLabError(error.code)
        finally:
            if asset_id is not None:
                try:
                    await self._gateway.delete(
                        base_url=request.gateway_url,
                        credential=request.api_key,
                        asset_id=asset_id,
                    )
                except GatewayClientError as error:
                    if primary_error is None:
                        primary_error = TestLabError(error.code)
        if primary_error is not None:
            raise primary_error
        if result is None:
            raise TestLabError("gateway_unavailable")
        return result

    @staticmethod
    def _decode(value: str) -> bytes:
        try:
            data = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as error:
            raise TestLabError("invalid_media_base64") from error
        if not data or len(data) > 2 * 1024 * 1024:
            raise TestLabError("media_size_invalid")
        return data

    @staticmethod
    def _prepare_payload(
        request: TestLabPreviewRequest,
        asset_id: str,
    ) -> dict[str, Any]:
        return {
            "routing_profile_id": (
                str(request.routing_profile_id) if request.routing_profile_id is not None else None
            ),
            "content": [
                {"type": "text", "text": request.user_request},
                {
                    "type": "media",
                    "media_type": request.media_type,
                    "source": {"kind": "asset_id", "asset_id": asset_id},
                    "filename": request.filename,
                    "declared_mime": request.declared_mime,
                },
            ],
            "target": {"registry_id": request.target_model},
            "conversion_profile": request.conversion_profile,
        }

    @staticmethod
    def _responses_payload(
        request: TestLabRunRequest,
        asset_id: str,
        target_model: str | None,
    ) -> dict[str, Any]:
        media_part: dict[str, object]
        if request.media_type == "image":
            media_part = {"type": "input_image", "asset_id": asset_id}
        else:
            media_part = {
                "type": "input_file",
                "asset_id": asset_id,
                "filename": request.filename,
            }
        return {
            **({"model": target_model} if target_model is not None else {}),
            **(
                {"reasoning_effort": request.reasoning_effort}
                if request.reasoning_effort != "provider_default"
                else {}
            ),
            "input": [
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": request.user_request},
                        media_part,
                    ],
                }
            ],
            "stream": False,
        }
