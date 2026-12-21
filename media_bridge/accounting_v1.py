"""Versioned, bodyless accounting envelopes shared with Eoul Gateway."""

from __future__ import annotations

import base64
import hashlib
from typing import Annotated, Any, Final, Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from pydantic import ConfigDict, Field, StringConstraints

from media_bridge.config_snapshot import canonical_json
from media_bridge.contracts import StrictModel

ACCOUNTING_VERSION: Final = "media-bridge-accounting/v1"
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}$")]
Amount = Annotated[int, Field(strict=True, ge=0, le=2**53 - 1)]


class AccountingBinding(StrictModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    request_digest: Digest
    trace_digest: Digest
    idempotency_digest: Digest
    asset_digest: Digest
    asset_bytes: Annotated[int, Field(strict=True, gt=0, le=2 * 1024 * 1024)]
    target_digest: Digest
    messages_digest: Digest
    policy_digest: Digest


class AccountingQuote(StrictModel):
    version: Literal["media-bridge-accounting/v1"] = ACCOUNTING_VERSION
    kind: Literal["quote"] = "quote"
    issuer: Literal["media-bridge"] = "media-bridge"
    quote_id: Identifier
    tenant_id: Identifier
    binding: AccountingBinding
    policy_revision: Amount
    price_stages: list[dict[str, Any]]
    cap_micros: Amount
    issued_at_ms: Amount
    expires_at_ms: Amount


class AccountingTicket(StrictModel):
    version: Literal["media-bridge-accounting/v1"]
    kind: Literal["ticket"]
    issuer: Literal["eoul"]
    organization_id: Identifier
    project_id: Identifier
    tenant_id: Identifier
    binding_digest: Digest
    quote_digest: Digest
    allocation_id: Identifier
    cap_micros: Amount
    policy_revision: Amount
    nonce: Identifier
    issued_at_ms: Amount
    expires_at_ms: Amount


class AccountingReceipt(StrictModel):
    version: Literal["media-bridge-accounting/v1"] = ACCOUNTING_VERSION
    kind: Literal["receipt"] = "receipt"
    issuer: Literal["media-bridge"] = "media-bridge"
    receipt_id: Identifier
    tenant_id: Identifier
    request_digest: Digest
    trace_digest: Digest
    binding_digest: Digest
    quote_digest: Digest
    ticket_digest: Digest
    allocation_id: Identifier
    policy_revision: Amount
    cap_micros: Amount
    state: Literal["PREPARED", "FAILED", "HOLD"]
    prepared_digest: Digest | None
    calculated_micros: Amount | None
    retained_micros: Amount
    attempts: list[dict[str, Any]]
    issued_at_ms: Amount
    expires_at_ms: Amount


class SignedAccountingEnvelope(StrictModel):
    key_id: Identifier
    payload: dict[str, Any]
    signature: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{86}$")]


def accounting_digest(value: object) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def signature_message(key_id: str, payload: dict[str, Any]) -> bytes:
    return b"media-bridge-accounting/v1\0" + canonical_json({"key_id": key_id, "payload": payload})


def sign_accounting(
    payload: StrictModel, key_id: str, key: Ed25519PrivateKey
) -> SignedAccountingEnvelope:
    body = payload.model_dump(mode="json")
    signature = key.sign(signature_message(key_id, body))
    return SignedAccountingEnvelope(
        key_id=key_id,
        payload=body,
        signature=base64.urlsafe_b64encode(signature).decode().rstrip("="),
    )


def verify_accounting(
    envelope: SignedAccountingEnvelope, keys: dict[str, Ed25519PublicKey]
) -> None:
    key = keys.get(envelope.key_id)
    if key is None:
        raise ValueError("accounting signer is untrusted")
    try:
        signature = base64.urlsafe_b64decode(envelope.signature + "==")
        if base64.urlsafe_b64encode(signature).decode().rstrip("=") != envelope.signature:
            raise ValueError("accounting signature encoding is invalid")
        key.verify(signature, signature_message(envelope.key_id, envelope.payload))
    except InvalidSignature as error:
        raise ValueError("accounting signature is invalid") from error
