"""Immutable signed-snapshot generations for the product Gateway."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from media_bridge.backends import AnalysisBackend
from media_bridge.config_snapshot import (
    MAX_SNAPSHOT_BYTES,
    SignedSnapshot,
    SnapshotVerificationError,
    SnapshotVerifier,
)
from media_bridge.gate import PreRequestGate
from media_bridge.receipts import GateReceiptSigner
from media_bridge.service import MediaBridgeService
from media_bridge.speech import is_speech_engine
from media_bridge_gateway.auth import SnapshotCredentialVerifier
from media_bridge_gateway.contracts import (
    DataPlaneSubject,
    GatewayResult,
    ResponsesDownstream,
)
from media_bridge_gateway.state import GatewayStateStore
from media_bridge_gateway.transaction import GatewayTransaction


@dataclass(frozen=True, slots=True)
class GatewayGeneration:
    version: int
    snapshot_id: str
    snapshot_digest: str
    gate: PreRequestGate
    downstream: ResponsesDownstream
    credential_verifier: SnapshotCredentialVerifier
    service: MediaBridgeService
    state_store: GatewayStateStore
    transaction: GatewayTransaction
    models: tuple[str, ...] = ()
    auto_model: str | None = None


def _auto_model_for_snapshot(
    *,
    registry_models: list[object],
    providers: object,
    routing_profiles: object,
    public_models: tuple[str, ...],
) -> str | None:
    if not isinstance(providers, list):
        return None
    profiles = routing_profiles if isinstance(routing_profiles, list) else []
    enabled_llm_ids = {
        provider.get("id")
        for provider in providers
        if isinstance(provider, dict)
        and provider.get("kind") == "llm"
        and provider.get("enabled") is True
        and isinstance(provider.get("id"), str)
    }
    for model in registry_models:
        if not isinstance(model, dict):
            continue
        model_id = model.get("id")
        if not isinstance(model_id, str) or model_id not in public_models:
            continue
        provider_id = model.get("provider_id")
        provider_ids = {provider_id} if isinstance(provider_id, str) else set()
        route_id = model.get("routing_profile_id")
        if not isinstance(route_id, str):
            default_route = next(
                (
                    route
                    for route in profiles
                    if isinstance(route, dict) and route.get("enabled") is not False
                ),
                None,
            )
            route_id = default_route.get("id") if isinstance(default_route, dict) else None
        route = next(
            (
                candidate
                for candidate in profiles
                if isinstance(candidate, dict) and candidate.get("id") == route_id
            ),
            None,
        )
        if isinstance(route, dict) and isinstance(route.get("llm_provider_ids"), list):
            provider_ids = {
                provider_id
                for provider_id in route["llm_provider_ids"]
                if isinstance(provider_id, str)
            }
        if provider_ids.intersection(enabled_llm_ids):
            return model_id
    return None


class GenerationFactory(Protocol):
    def build(self, snapshot: SignedSnapshot) -> GatewayGeneration: ...


def _snapshot_analysis_profile(
    snapshot: SignedSnapshot, vision_catalog_id: str | None = "openai-vision"
) -> Literal["generic", "document"] | None:
    # Legacy installation snapshots without routing data used the combined profile.
    if "routing_profiles" not in snapshot.body:
        return "generic"
    routes = snapshot.body.get("routing_profiles")
    providers = snapshot.body.get("providers")
    if not isinstance(routes, list) or not isinstance(providers, list):
        return None
    catalog = {
        p.get("id"): p.get("catalog_id")
        for p in providers
        if isinstance(p, dict) and p.get("enabled") is True and isinstance(p.get("id"), str)
        and isinstance(p.get("catalog_id"), str)
    }
    # Images and documents never go to a speech engine, so one in the route changes nothing here.
    speech = {
        p.get("id")
        for p in providers
        if isinstance(p, dict) and is_speech_engine(p.get("capabilities"))
    }
    plans: set[frozenset[object]] = set()
    for route in routes:
        if not isinstance(route, dict) or route.get("enabled") is not True:
            continue
        selected = route.get("analysis_provider_ids")
        if isinstance(selected, list) and selected:
            selected = [
                item for item in selected if not isinstance(item, str) or item not in speech
            ]
            if not selected:
                continue
        if not isinstance(selected, list) or not selected or any(
            not isinstance(item, str) or item not in catalog for item in selected
        ):
            return None
        plans.add(frozenset(catalog[item] for item in selected))
        if any(list(catalog.values()).count(catalog[item]) != 1 for item in selected):
            return None
    # Eoul's external target ID is not a Bridge model ID. An unambiguous configured
    # analysis plan is required; do not select an arbitrary enabled routing profile.
    if plans == {frozenset({"upstage-document-parse"})}:
        return "document"
    # Only the provider this process was built with may receive the images.
    if plans == {frozenset({"upstage-document-parse", vision_catalog_id})}:
        return "generic"
    return None


class GatewayTransactionFactory:
    """Build Core gate and downstream from the same verified snapshot."""

    def __init__(
        self,
        *,
        gate_factory: Callable[[SignedSnapshot], PreRequestGate],
        downstream_factory: Callable[[SignedSnapshot], ResponsesDownstream],
        receipt_signer: GateReceiptSigner,
        state_store_factory: Callable[[], GatewayStateStore],
        credential_pepper: bytes,
        analysis_backends_factory: (
            Callable[[SignedSnapshot], dict[str, AnalysisBackend]] | None
        ) = None,
        vision_catalog_id: str | None = "openai-vision",
    ) -> None:
        self._vision_catalog_id = vision_catalog_id
        self._gate_factory = gate_factory
        self._downstream_factory = downstream_factory
        self._receipt_signer = receipt_signer
        self._state_store = state_store_factory()
        self._credential_pepper = credential_pepper
        self._analysis_backends_factory = analysis_backends_factory

    def build(self, snapshot: SignedSnapshot) -> GatewayGeneration:
        gate = self._gate_factory(snapshot)
        gate.analysis_profile = _snapshot_analysis_profile(snapshot, self._vision_catalog_id)
        downstream = self._downstream_factory(snapshot)
        credential_verifier = SnapshotCredentialVerifier(
            snapshot=snapshot,
            pepper=self._credential_pepper,
        )
        analysis_backends = (
            self._analysis_backends_factory(snapshot)
            if self._analysis_backends_factory is not None
            else {}
        )
        service = MediaBridgeService(gate=gate, analysis_backends=analysis_backends)
        state_store = self._state_store
        transaction = GatewayTransaction(
            gate=gate,
            downstream=downstream,
            receipt_signer=self._receipt_signer,
            state_store=state_store,
            snapshot_version=snapshot.version,
        )
        registry = snapshot.body.get("registry")
        registry_models = (
            registry.get("models", []) if isinstance(registry, dict) else []
        )
        configured_models = snapshot.body.get("models", registry_models)
        if not isinstance(configured_models, list):
            configured_models = []
        model_names: list[str] = []
        for item in configured_models:
            if isinstance(item, str) and item:
                model_names.append(item)
            elif isinstance(item, dict):
                model_id = item.get("id")
                if isinstance(model_id, str) and model_id:
                    model_names.append(model_id)
        models = tuple(model_names)
        auto_model = _auto_model_for_snapshot(
            registry_models=registry_models if isinstance(registry_models, list) else [],
            providers=snapshot.body.get("providers"),
            routing_profiles=snapshot.body.get("routing_profiles"),
            public_models=models,
        )
        return GatewayGeneration(
            version=snapshot.version,
            snapshot_id=str(snapshot.snapshot_id),
            snapshot_digest=snapshot.digest,
            gate=gate,
            downstream=downstream,
            credential_verifier=credential_verifier,
            service=service,
            state_store=state_store,
            transaction=transaction,
            models=models,
            auto_model=auto_model,
        )


class VerifiedSnapshotRuntime:
    """Verify and atomically swap generations while retaining the last valid one."""

    def __init__(
        self,
        *,
        verifier: SnapshotVerifier,
        generation_factory: GenerationFactory,
    ) -> None:
        self._verifier = verifier
        self._generation_factory = generation_factory
        self._lock = threading.Lock()
        self._current: GatewayGeneration | None = None

    def load(self, path: Path) -> GatewayGeneration:
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_SNAPSHOT_BYTES:
                raise SnapshotVerificationError("snapshot file is unavailable or oversized")
            serialized = path.read_text(encoding="utf-8")
        except OSError as error:
            raise SnapshotVerificationError("snapshot file could not be read") from error
        candidate = self._verifier.verify_json(serialized)
        with self._lock:
            if self._current is not None and candidate.version <= self._current.version:
                raise SnapshotVerificationError("snapshot version is stale or replayed")
        generation = self._generation_factory.build(candidate)
        with self._lock:
            if self._current is not None and candidate.version <= self._current.version:
                raise SnapshotVerificationError("snapshot version is stale or replayed")
            self._current = generation
            return generation

    def current(self) -> GatewayGeneration:
        with self._lock:
            if self._current is None:
                raise SnapshotVerificationError("no valid snapshot generation has been loaded")
            return self._current

    async def invoke(self, payload: object, *, subject: DataPlaneSubject) -> GatewayResult:
        generation = self.current()
        return await generation.transaction.invoke(payload, subject=subject)


class SnapshotFileReloader:
    """Apply atomic signed-snapshot replacements while retaining the LKG."""

    def __init__(self, *, path: Path, runtime: VerifiedSnapshotRuntime) -> None:
        self._path = path
        self._runtime = runtime
        self._lock = threading.Lock()
        self._seen: tuple[int, int, int, int] | None = None

    def refresh_if_changed(self) -> bool:
        with self._lock:
            try:
                stat = self._path.stat()
            except OSError:
                return False
            fingerprint = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
            if fingerprint == self._seen:
                return False
            self._seen = fingerprint
            try:
                self._runtime.load(self._path)
            except (SnapshotVerificationError, ValueError):
                return False
            return True
