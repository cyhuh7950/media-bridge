"""Bodyless operational events for the product Gateway."""

from __future__ import annotations

import logging
import queue
import re
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from media_bridge_gateway.provider_accounting import current_provider_request

_SAFE_CODE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_MODEL_ID = re.compile(r"^[a-z0-9][a-z0-9./:_-]{0,127}$")
_TENANT_ID = re.compile(r"^client-[A-Za-z0-9_-]{1,32}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_FIELD_NAME = re.compile(r"[a-z][a-z0-9_]{0,39}(?:\.[a-z][a-z0-9_]{0,39})?")
_MAX_LOGGED_FIELDS = 20
LatencyBucket = Literal["lt_100ms", "lt_500ms", "lt_1s", "lt_5s", "gte_5s"]
SizeBucket = Literal["lt_2kb", "lt_64kb", "lt_1mb", "gte_1mb"]


@dataclass(frozen=True, slots=True)
class GatewayEvent:
    request_id: str
    event_type: str
    model_id: str | None
    policy_version: int | None
    status_code: str
    latency_bucket: LatencyBucket
    size_bucket: SizeBucket | None
    elapsed_ms: int = 0
    tenant_id: str | None = None
    canonical_request_digest: str | None = None
    trace_digest: str | None = None

    def __post_init__(self) -> None:
        if not self.request_id or len(self.request_id) > 64:
            raise ValueError("Gateway event request identifier is invalid")
        if _SAFE_CODE.fullmatch(self.event_type) is None:
            raise ValueError("Gateway event type is invalid")
        if self.model_id is not None and _MODEL_ID.fullmatch(self.model_id) is None:
            raise ValueError("Gateway event model identifier is invalid")
        if self.policy_version is not None and self.policy_version < 0:
            raise ValueError("Gateway event policy version is invalid")
        if _SAFE_CODE.fullmatch(self.status_code) is None:
            raise ValueError("Gateway event status code is invalid")
        if self.tenant_id is not None and _TENANT_ID.fullmatch(self.tenant_id) is None:
            raise ValueError("Gateway event tenant identifier is invalid")
        if (self.canonical_request_digest is None) != (self.trace_digest is None):
            raise ValueError("Incomplete Gateway event correlation")
        if self.canonical_request_digest is not None and (
            self.tenant_id is None
            or not _DIGEST.fullmatch(self.canonical_request_digest)
            or not _DIGEST.fullmatch(self.trace_digest or "")
        ):
            raise ValueError("Gateway event correlation is invalid")


class GatewayEventSink(Protocol):
    def emit(self, event: GatewayEvent) -> None: ...


class NullGatewayEventSink:
    def emit(self, event: GatewayEvent) -> None:
        del event


class FailureLoggingEventSink:
    def emit(self, event: GatewayEvent) -> None:
        code = event.status_code
        if code.startswith("downstream_"):
            stage = "model"
        elif code.startswith("ocr_"):
            stage = "ocr"
        else:
            return
        logging.getLogger(__name__).warning(
            "gateway_failure request_id=%r stage=%s model=%s error=%s elapsed_ms=%d",
            event.request_id, stage, event.model_id, code, event.elapsed_ms,
        )


class EventWriter(Protocol):
    def write(self, *args: Any, **event: Any) -> None: ...


class BackgroundEventWriter:
    """Write events one by one on a thread of their own, so no request waits for the database.

    Events beyond ``max_pending`` are dropped and named in the log.
    """

    def __init__(self, writer: EventWriter, *, max_pending: int = 1000) -> None:
        self._writer = writer
        self._pending: queue.Queue[dict[str, Any] | None] = queue.Queue(maxsize=max_pending)
        # A daemon, because a stalled database must not keep the process from ending.
        self._thread = threading.Thread(target=self._run, name="gateway-events", daemon=True)
        self._thread.start()

    def write(self, **event: Any) -> None:
        try:
            self._pending.put_nowait(event)
        except queue.Full:
            logging.getLogger(__name__).warning(
                "gateway_operational_event_dropped request_id=%r", event.get("request_id")
            )

    def close(self, *, timeout: float = 5) -> None:
        """Write what is waiting, but give up after ``timeout`` seconds."""

        deadline = time.monotonic() + timeout
        try:
            self._pending.put(None, timeout=timeout)
        except queue.Full:
            pass
        else:
            self._thread.join(max(0.0, deadline - time.monotonic()))
        if self._thread.is_alive():
            logging.getLogger(__name__).warning("gateway_operational_events_unwritten")

    def _run(self) -> None:
        while (event := self._pending.get()) is not None:
            try:
                self._writer.write(**event)
            except Exception as error:
                logging.getLogger(__name__).warning(
                    "gateway_operational_event_write_failed request_id=%r error=%s",
                    event.get("request_id"), type(error).__name__,
                )


class PersistentGatewayEventSink:
    """Persist safe operational metadata through the existing control-plane writer."""

    def __init__(self, writer: EventWriter) -> None:
        self._writer = writer
        self._failure_log = FailureLoggingEventSink()

    def emit(self, event: GatewayEvent) -> None:
        self._failure_log.emit(event)
        self._writer.write(
            request_id=event.request_id,
            event_type=event.event_type,
            model_id=event.model_id,
            policy_version=event.policy_version,
            status_code=event.status_code,
            latency_bucket=event.latency_bucket,
            size_bucket=event.size_bucket,
            tenant_id=event.tenant_id,
            canonical_request_digest=event.canonical_request_digest,
            trace_digest=event.trace_digest,
            created_at=datetime.now(UTC),
        )


def log_rejected_fields(fields: Iterable[str], *, model: str) -> None:
    """Name the fields a request was refused for. Values and the body are never logged."""

    # The caller chooses the names of unknown fields, so only plain ones are repeated.
    names = {name if _FIELD_NAME.fullmatch(name) else "other" for name in fields}
    if not names:
        return
    context = current_provider_request.get()
    logging.getLogger(__name__).warning(
        "gateway_rejected_fields request_id=%r model=%s fields=%s",
        context.request_id if context is not None else None,
        model,
        ",".join(sorted(names)[:_MAX_LOGGED_FIELDS]),
    )


def log_stream_failure(code: str, *, model: str | None) -> None:
    """Record a failure at once; the request event follows only when the stream is over."""

    context = current_provider_request.get()
    logging.getLogger(__name__).warning(
        "gateway_stream_failure request_id=%r model=%s error=%s",
        context.request_id if context is not None else None,
        model,
        code,
    )


def latency_bucket(elapsed_seconds: float) -> LatencyBucket:
    if elapsed_seconds < 0.1:
        return "lt_100ms"
    if elapsed_seconds < 0.5:
        return "lt_500ms"
    if elapsed_seconds < 1:
        return "lt_1s"
    if elapsed_seconds < 5:
        return "lt_5s"
    return "gte_5s"


def size_bucket(size_bytes: int) -> SizeBucket:
    if size_bytes < 2 * 1024:
        return "lt_2kb"
    if size_bytes < 64 * 1024:
        return "lt_64kb"
    if size_bytes < 1024 * 1024:
        return "lt_1mb"
    return "gte_1mb"


def emit_safely(sink: GatewayEventSink, event: GatewayEvent) -> bool:
    """Keep observability failure from corrupting an already-issued model result."""

    try:
        sink.emit(event)
    except Exception:
        logging.getLogger(__name__).warning("gateway_operational_event_write_failed")
        return False
    return True


__all__ = [
    "BackgroundEventWriter",
    "EventWriter",
    "GatewayEvent",
    "GatewayEventSink",
    "NullGatewayEventSink",
    "emit_safely",
    "latency_bucket",
    "size_bucket",
]
