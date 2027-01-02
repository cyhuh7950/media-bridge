"""Executable product Gateway composition from strict environment settings."""

from __future__ import annotations

import asyncio
import base64
import binascii
import os
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import uvicorn
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from sqlalchemy import select
from starlette.types import ASGIApp

from media_bridge.acquisition import MediaAcquirer
from media_bridge.assets import AssetStore
from media_bridge.audio_cleaner import AudioCleaner
from media_bridge.backends import (
    AnalysisBackend,
    AnthropicVisionBackend,
    BackendStatus,
    OpenAICompatibleVisionBackend,
    SolarAnalysisBackend,
    UpstageOcrBackend,
    VisionBackend,
    VisionResult,
    load_secret,
)
from media_bridge.config_snapshot import SignedSnapshot, SnapshotVerifier
from media_bridge.gate import DEFAULT_PARALLEL_MEDIA, PreRequestGate
from media_bridge.llm_backends import build_llm_backend
from media_bridge.pdf_pipeline import PdfiumPageRenderer
from media_bridge.preparation_v2 import v2_settings_from_environment
from media_bridge.receipts import GateReceiptSigner
from media_bridge.runtime_snapshot import capability_registry_from_snapshot
from media_bridge.speech import SpeechBackend, SpeechToTextBackend, is_speech_engine
from media_bridge_control.audit import OperationalEventWriter
from media_bridge_control.configuration import ConfigurationService
from media_bridge_control.db import Database
from media_bridge_control.models import Provider
from media_bridge_control.security import SecurityContext
from media_bridge_gateway.accounted_v2 import AccountedV2Service
from media_bridge_gateway.app import build_gateway_app
from media_bridge_gateway.contracts import ResponsesDownstream
from media_bridge_gateway.downstream import ProviderResponsesDownstream
from media_bridge_gateway.events import BackgroundEventWriter, PersistentGatewayEventSink
from media_bridge_gateway.provider_accounting import (
    ProviderAttemptWriter,
    RecordedOcrBackend,
    RecordedSpeechBackend,
    RecordedVisionBackend,
)
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter
from media_bridge_gateway.runtime import (
    GatewayTransactionFactory,
    SnapshotFileReloader,
    VerifiedSnapshotRuntime,
)
from media_bridge_gateway.speech_route import TranscriptCache, speech_engines
from media_bridge_gateway.state import GatewayStateStore


class GatewayConfigurationError(RuntimeError):
    pass


class _UnavailableVisionBackend:
    """Keep the gateway available when no optional Vision Provider is registered."""

    async def describe(
        self,
        *,
        data: bytes,
        mime_type: str,
        profile: str,
    ) -> VisionResult:
        del data, mime_type, profile
        return VisionResult(BackendStatus.FAILURE, error_code="configuration")


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise GatewayConfigurationError(f"required environment setting {name} is missing")
    return value


def _absolute_path(name: str) -> Path:
    path = Path(_required(name))
    if not path.is_absolute() or path.is_symlink():
        raise GatewayConfigurationError(f"{name} must be an absolute non-symlink path")
    return path


def _backend_tls_verify() -> bool | str:
    name = "MEDIA_BRIDGE_BACKEND_CA_FILE"
    if not os.environ.get(name, "").strip():
        return True
    path = _absolute_path(name)
    try:
        if not path.is_file():
            raise GatewayConfigurationError(f"{name} must reference a regular file")
    except OSError as error:
        raise GatewayConfigurationError(f"{name} is unavailable") from error
    return str(path)


def _integer(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except ValueError as error:
        raise GatewayConfigurationError(f"{name} must be an integer") from error
    if value < minimum or value > maximum:
        raise GatewayConfigurationError(f"{name} is outside the allowed range")
    return value


def _public_key() -> bytes:
    encoded = load_secret(
        "MEDIA_BRIDGE_SNAPSHOT_PUBLIC_KEY",
        "MEDIA_BRIDGE_SNAPSHOT_PUBLIC_KEY_FILE",
    )
    try:
        value = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    except (binascii.Error, ValueError) as error:
        raise GatewayConfigurationError("snapshot public key is invalid") from error
    if len(value) != 32:
        raise GatewayConfigurationError("snapshot public key is invalid")
    return value


@dataclass(slots=True)
class GatewayProcess:
    app: ASGIApp
    runtime: VerifiedSnapshotRuntime
    asset_store: AssetStore
    downstream: ResponsesDownstream
    http_client: httpx.AsyncClient
    database: Database
    event_writer: BackgroundEventWriter

    async def close(self) -> None:
        try:
            self.runtime.current().state_store.clear()
            self.asset_store.clear()
        finally:
            try:
                # First, because a connection left from the server's loop can fail to close.
                self.event_writer.close()
                await self.downstream.close()
            finally:
                try:
                    await self.http_client.aclose()
                finally:
                    self.database.close()


async def _close_partial_http_resources(
    *,
    downstream: ResponsesDownstream | None,
    client: httpx.AsyncClient | None,
) -> None:
    if downstream is not None:
        with suppress(Exception):
            await downstream.close()
    if client is not None:
        with suppress(Exception):
            await client.aclose()


def _cleanup_partial_build(
    *,
    downstream: ResponsesDownstream | None,
    client: httpx.AsyncClient | None,
    runtime: VerifiedSnapshotRuntime | None,
    asset_store: AssetStore,
) -> None:
    if runtime is not None:
        with suppress(Exception):
            runtime.current().state_store.clear()
    with suppress(Exception):
        asset_store.clear()
    close = _close_partial_http_resources(downstream=downstream, client=client)
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(close)
    else:
        loop.create_task(close)


def build_gateway_process_from_environment() -> GatewayProcess:
    key_id = _required("MEDIA_BRIDGE_SNAPSHOT_KEY_ID")
    verifier = SnapshotVerifier({key_id: _public_key()})
    snapshot_path = _absolute_path("MEDIA_BRIDGE_SNAPSHOT_PATH")
    asset_store = AssetStore(_absolute_path("MEDIA_BRIDGE_ASSET_ROOT"))
    credential_pepper = load_secret(
        "MEDIA_BRIDGE_GATEWAY_AUTH_PEPPER",
        "MEDIA_BRIDGE_GATEWAY_AUTH_PEPPER_FILE",
    ).encode()
    receipt_signer = GateReceiptSigner(
        secret=load_secret(
            "MEDIA_BRIDGE_RECEIPT_SECRET",
            "MEDIA_BRIDGE_RECEIPT_SECRET_FILE",
        ).encode()
    )
    client: httpx.AsyncClient | None = None
    downstream: ResponsesDownstream | None = None
    runtime: VerifiedSnapshotRuntime | None = None
    database: Database | None = None
    event_writer: BackgroundEventWriter | None = None
    try:
        model_timeout = _integer(
            "MEDIA_BRIDGE_MODEL_READ_TIMEOUT_SECONDS", 30, minimum=1, maximum=300
        )
        # The backends share 20 connections, so one request may not take them all.
        parallel_media = _integer(
            "MEDIA_BRIDGE_PARALLEL_MEDIA", DEFAULT_PARALLEL_MEDIA, minimum=1, maximum=16
        )
        speech_timeout = _integer(
            "MEDIA_BRIDGE_SPEECH_TIMEOUT_SECONDS", 30, minimum=1, maximum=300
        )
        # Kept outside the gate, which every publication replaces. Zero keeps nothing.
        transcripts = TranscriptCache(ttl_seconds=_integer(
            "MEDIA_BRIDGE_TRANSCRIPT_REUSE_SECONDS", 1_800, minimum=0, maximum=86_400
        ))
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(30),
            follow_redirects=False,
            trust_env=False,
            verify=_backend_tls_verify(),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        cleaner_url = os.environ.get("MEDIA_BRIDGE_AUDIO_CLEANER_URL", "").strip()
        try:
            # Without the container only recordings fail; images and text go on as before.
            cleaner = AudioCleaner(cleaner_url, client) if cleaner_url else None
        except ValueError as error:
            raise GatewayConfigurationError(
                "MEDIA_BRIDGE_AUDIO_CLEANER_URL is invalid"
            ) from error
        database_url = load_secret(
            "MEDIA_BRIDGE_CONTROL_DATABASE_URL",
            "MEDIA_BRIDGE_CONTROL_DATABASE_URL_FILE",
        )
        database = Database(database_url)
        db = database
        security = SecurityContext(pepper=credential_pepper)

        def db_provider(catalog_id: str, *, required: bool = True) -> Provider | None:
            with db.session() as session:
                provider = session.scalar(
                    select(Provider).where(
                        Provider.catalog_id == catalog_id,
                        Provider.enabled.is_(True),
                    )
                )
            if provider is None and required:
                raise ValueError("provider is not configured")
            return provider

        def db_provider_by_id(provider_id: str) -> Provider:
            try:
                parsed_id = UUID(provider_id)
            except (TypeError, ValueError) as error:
                raise ValueError("provider is not configured") from error
            with db.session() as session:
                provider = session.get(Provider, parsed_id)
            if provider is None or not provider.enabled:
                raise ValueError("provider is not configured")
            return provider

        def db_provider_credential(provider_id: str) -> str:
            provider = db_provider_by_id(provider_id)
            if not provider.encrypted_api_key:
                raise ValueError("provider credential is not configured")
            return security.decrypt_secret(provider.encrypted_api_key)

        ocr_provider = db_provider("upstage-document-parse", required=False)
        if ocr_provider is None:
            with db.session() as session:
                ocr_provider = next(
                    (
                        item
                        for item in session.scalars(
                            select(Provider).where(
                                Provider.kind == "analysis",
                                Provider.enabled.is_(True),
                            ).order_by(Provider.name)
                        )
                        # A speech engine cannot read documents.
                        if not is_speech_engine(item.capabilities)
                    ),
                    None,
                )
        if ocr_provider is None:
            raise GatewayConfigurationError("analysis Provider is not configured")
        vision_provider = db_provider("openai-vision", required=False) or db_provider(
            "anthropic-vision", required=False
        )
        solar_provider = db_provider("upstage-solar", required=False)
        ocr = UpstageOcrBackend(
            endpoint=ocr_provider.endpoint,
            api_key_env=None,
            credential_loader=lambda: db_provider_credential(str(ocr_provider.id)),
            client=client,
        )
        vision: VisionBackend
        if vision_provider is None:
            vision = _UnavailableVisionBackend()
        else:
            if not vision_provider.model_id:
                raise GatewayConfigurationError("vision Provider model is not configured")
            vision_id = str(vision_provider.id)
            vision_target = (vision_provider.catalog_id, vision_provider.endpoint)

            def vision_credential() -> str:
                current = db_provider_by_id(vision_id)
                if (current.catalog_id, current.endpoint) != vision_target:
                    # Never send one company's key to another company's endpoint.
                    raise ValueError("vision provider changed; restart the gateway")
                return db_provider_credential(vision_id)

            vision_backend = (
                AnthropicVisionBackend
                if vision_provider.catalog_id == "anthropic-vision"
                else OpenAICompatibleVisionBackend
            )
            vision = vision_backend(
                endpoint=vision_provider.endpoint,
                model=vision_provider.model_id,
                api_key_env=None,
                credential_loader=vision_credential,
                client=client,
            )
        solar = None
        if solar_provider is not None:
            solar_endpoint = solar_provider.endpoint.rstrip("/")
            if not solar_endpoint.endswith("/chat/completions"):
                solar_endpoint = f"{solar_endpoint}/chat/completions"
            solar_model = solar_provider.model_id or "solar-pro4"
            solar = SolarAnalysisBackend(
                endpoint=solar_endpoint,
                model=solar_model,
                api_key_env=None,
                credential_loader=lambda: db_provider_credential(str(solar_provider.id)),
                client=client,
                read_timeout_seconds=model_timeout if model_timeout != 30 else None,
            )

        def provider_backend(provider: dict[str, object]) -> AnalysisBackend:
            provider_id = provider.get("id")
            if not isinstance(provider_id, str) or not provider_id:
                raise ValueError("provider identifier is invalid")

            def credential_loader() -> str:
                return db_provider_credential(provider_id)

            return build_llm_backend(
                provider,
                credential_loader=credential_loader,
                client=client,
                read_timeout_seconds=(
                    model_timeout
                    if provider.get("catalog_id") == "upstage-solar" and model_timeout != 30
                    else None
                ),
            )

        def connect_speech(published: Mapping[str, Any]) -> SpeechBackend:
            provider_id = str(published["id"])
            watched = ("endpoint", "protocol", "model_id", "secret_ref", "has_api_key")

            def credential() -> str | None:
                row = db_provider_by_id(provider_id)
                current = ConfigurationService._provider(row)
                if any(current[name] != published.get(name) for name in watched):
                    # Neither the recording nor the key may follow an unpublished change.
                    raise ValueError("speech provider changed; publish the settings")
                if not row.encrypted_api_key and row.secret_ref_kind == "db":  # noqa: S105
                    # Engines inside a company often need no key.
                    return None
                return db_provider_credential(provider_id)

            return RecordedSpeechBackend(
                SpeechToTextBackend(
                    protocol=str(published.get("protocol")),
                    endpoint=str(published.get("endpoint")),
                    model=published.get("model_id"),
                    credential_loader=credential,
                    client=client,
                ),
                attempt_writer,
                provider_id,
                published.get("model_id"),
            )

        def downstream_factory(snapshot: SignedSnapshot) -> ProviderResponsesDownstream:
            return ProviderResponsesDownstream(
                snapshot=snapshot.body,
                receipt_signer=receipt_signer,
                backend_factory=provider_backend,
            )

        def gate_factory(snapshot: SignedSnapshot) -> PreRequestGate:
            return PreRequestGate(
                registry=capability_registry_from_snapshot(snapshot),
                acquirer=MediaAcquirer(asset_store=asset_store),
                ocr_backend=RecordedOcrBackend(ocr, attempt_writer, str(ocr_provider.id)),
                vision_backend=(RecordedVisionBackend(
                    vision, attempt_writer, str(vision_provider.id), vision_provider.model_id
                ) if vision_provider and vision_provider.model_id else vision),
                receipt_signer=receipt_signer,
                pdf_renderer=PdfiumPageRenderer(),
                parallel_media=parallel_media,
                speech_engine_for=speech_engines(
                    snapshot.body,
                    connect=connect_speech,
                    cleaner=cleaner,
                    cache=transcripts,
                    timeout_seconds=speech_timeout,
                ),
            )

        attempt_writer = ProviderAttemptWriter(db)
        factory = GatewayTransactionFactory(
            gate_factory=gate_factory,
            downstream_factory=downstream_factory,
            receipt_signer=receipt_signer,
            state_store_factory=GatewayStateStore,
            credential_pepper=credential_pepper,
            analysis_backends_factory=lambda _snapshot: (
                {"solar": solar} if solar is not None else {}
            ),
            vision_catalog_id=vision_provider.catalog_id if vision_provider else None,
        )
        runtime = VerifiedSnapshotRuntime(verifier=verifier, generation_factory=factory)
        runtime.load(snapshot_path)
        downstream = runtime.current().downstream
        try:
            v2_settings = v2_settings_from_environment(os.environ)
        except ValueError as error:
            raise GatewayConfigurationError(str(error)) from error
        accounting = None
        accounting_key_id = os.environ.get("MEDIA_BRIDGE_ACCOUNTING_BRIDGE_KEY_ID", "").strip()
        if accounting_key_id:
            private_key = serialization.load_pem_private_key(load_secret(
                "MEDIA_BRIDGE_ACCOUNTING_BRIDGE_PRIVATE_KEY"
            ).encode(), password=None)
            public_key = serialization.load_pem_public_key(load_secret(
                "MEDIA_BRIDGE_ACCOUNTING_EOUL_PUBLIC_KEY"
            ).encode())
            if (not isinstance(private_key, Ed25519PrivateKey)
                    or not isinstance(public_key, Ed25519PublicKey)):
                raise GatewayConfigurationError("accounting requires Ed25519 keys")
            accounting = AccountedV2Service(
                db, bridge_key_id=accounting_key_id, bridge_key=private_key,
                ticket_keys={_required("MEDIA_BRIDGE_ACCOUNTING_EOUL_KEY_ID"): public_key},
                ocr_provider=str(ocr_provider.id),
                vision_provider=str(vision_provider.id) if vision_provider else None,
                vision_model=vision_provider.model_id if vision_provider else None,
            )
        event_writer = BackgroundEventWriter(OperationalEventWriter(db))
        app = build_gateway_app(
            runtime=runtime,
            event_sink=PersistentGatewayEventSink(event_writer),
            accounting=accounting,
            v2_settings=v2_settings,
            v2_allowed_hosts=tuple(
                host.strip()
                for host in os.environ.get("MEDIA_BRIDGE_V2_ALLOWED_HOSTS", "").split(",")
                if host.strip()
            ),
            asset_store=asset_store,
            snapshot_reloader=SnapshotFileReloader(path=snapshot_path, runtime=runtime),
            rate_limiter=CredentialRouteRateLimiter(
                capacity=_integer(
                    "MEDIA_BRIDGE_GATEWAY_RATE_CAPACITY",
                    60,
                    minimum=1,
                    maximum=10_000,
                ),
                refill_per_second=float(
                    _integer(
                        "MEDIA_BRIDGE_GATEWAY_RATE_PER_SECOND",
                        10,
                        minimum=1,
                        maximum=1_000,
                    )
                ),
                max_keys=_integer(
                    "MEDIA_BRIDGE_GATEWAY_RATE_MAX_KEYS",
                    100_000,
                    minimum=1,
                    maximum=1_000_000,
                ),
                idle_ttl_seconds=600,
            ),
        )
        return GatewayProcess(
            app=app,
            runtime=runtime,
            asset_store=asset_store,
            downstream=downstream,
            http_client=client,
            database=database,
            event_writer=event_writer,
        )
    except BaseException:
        _cleanup_partial_build(
            downstream=downstream,
            client=client,
            runtime=runtime,
            asset_store=asset_store,
        )
        if event_writer is not None:
            event_writer.close()
        if database is not None:
            database.close()
        raise


def run_gateway() -> None:
    host = os.environ.get("MEDIA_BRIDGE_GATEWAY_HOST", "127.0.0.1")
    port = _integer("MEDIA_BRIDGE_GATEWAY_PORT", 8001, minimum=1, maximum=65_535)
    process = build_gateway_process_from_environment()
    try:
        uvicorn.run(
            process.app,
            host=host,
            port=port,
            access_log=False,
            server_header=False,
        )
    finally:
        asyncio.run(process.close())
