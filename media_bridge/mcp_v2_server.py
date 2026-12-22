"""MCP registration for the additive media-bridge-interop/v2 preparation contract."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

from mcp.server import MCPServer

from media_bridge.accounting_v1 import (
    ACCOUNTING_VERSION,
    AccountingBinding,
    SignedAccountingEnvelope,
)
from media_bridge.contracts_v2 import (
    AssetReference,
    HopMetadata,
    InteropV2Request,
    InteropV2Result,
    TargetCapabilitySnapshot,
    TransformationPolicy,
)

INTEROP_V2 = "media-bridge-interop/v2"

PrepareV2 = Callable[[InteropV2Request, str], Awaitable[InteropV2Result]]


@dataclass(frozen=True, slots=True)
class AccountingTools:
    quote: Callable[[AccountingBinding], Awaitable[dict[str, Any]]]
    prepare: Callable[
        [InteropV2Request, SignedAccountingEnvelope, SignedAccountingEnvelope],
        Awaitable[dict[str, Any]],
    ]
    receipt: Callable[[str], Awaitable[dict[str, Any]]]
    corrections: Callable[[str], Awaitable[dict[str, Any]]] | None = None


def schema_digest() -> str:
    """Digest of the published request and result schemas that consumers pin."""

    document = {
        "request": InteropV2Request.model_json_schema(),
        "result": InteropV2Result.model_json_schema(),
    }
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _advertise(server: MCPServer[None], accounting: bool = False) -> None:
    # The SDK's HTTP path calls this without arguments, so it never sends experimental values.
    lowlevel = server._lowlevel_server
    create = lowlevel.create_initialization_options
    experimental: dict[str, dict[str, Any]] = {
        INTEROP_V2: {"versions": [INTEROP_V2], "schema_digest": schema_digest()}
    }
    if accounting:
        experimental[ACCOUNTING_VERSION] = {"versions": [ACCOUNTING_VERSION]}

    def create_with_interop(*args: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("experimental_capabilities", experimental)
        return create(*args, **kwargs)

    lowlevel.create_initialization_options = create_with_interop  # type: ignore[method-assign]


def build_mcp_v2_server(
    prepare: PrepareV2,
    *,
    tenant_provider: Callable[[], str],
    accounting: AccountingTools | None = None,
) -> MCPServer[None]:
    server: MCPServer[None] = MCPServer(
        name="nonvision-media-bridge-interop",
        title="Non-Vision Media Bridge Interop",
        description="Fail-closed media-bridge-interop/v2 preparation",
        version="2.0.0",
    )

    @server.tool(structured_output=True)
    async def prepare_for_model(
        contract_version: Literal["media-bridge-interop/v2"],
        request_id: str,
        trace_id: str,
        idempotency_key: str,
        mode: Literal["standalone", "host_managed", "eoul"],
        canonical_messages: list[dict[str, Any]],
        target: TargetCapabilitySnapshot,
        hop: HopMetadata,
        host_id: str | None = None,
        assets: list[AssetReference] | None = None,
        transformation_policy: TransformationPolicy | None = None,
        original_retention: Literal["delete_after_transform"] = "delete_after_transform",
    ) -> InteropV2Result:
        request = InteropV2Request(
            contract_version=contract_version,
            request_id=request_id,
            trace_id=trace_id,
            idempotency_key=idempotency_key,
            mode=mode,
            host_id=host_id,
            canonical_messages=canonical_messages,
            assets=assets or [],
            target=target,
            transformation_policy=transformation_policy or TransformationPolicy(),
            original_retention=original_retention,
            hop=hop,
        )
        return await prepare(request, tenant_provider())

    if accounting is not None:
        @server.tool(structured_output=True)
        async def quote_accounting(binding: AccountingBinding) -> dict[str, Any]:
            return await accounting.quote(binding)

        @server.tool(structured_output=True)
        async def prepare_for_model_accounted(
            request: InteropV2Request,
            quote: SignedAccountingEnvelope,
            ticket: SignedAccountingEnvelope,
        ) -> dict[str, Any]:
            return await accounting.prepare(request, quote, ticket)

        @server.tool(structured_output=True)
        async def get_accounting_receipt(idempotency_digest: str) -> dict[str, Any]:
            return await accounting.receipt(idempotency_digest)

        if accounting.corrections is not None:
            @server.tool(structured_output=True)
            async def get_accounting_corrections(idempotency_digest: str) -> dict[str, Any]:
                assert accounting.corrections is not None
                return await accounting.corrections(idempotency_digest)

    _advertise(server, accounting is not None)
    return server


__all__ = ["INTEROP_V2", "PrepareV2", "build_mcp_v2_server", "schema_digest"]
