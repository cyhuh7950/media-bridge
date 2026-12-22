"""One signed ticket can settle several images."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from media_bridge.accounting_v1 import accounting_digest
from media_bridge.contracts_v2 import InteropV2Request
from media_bridge_control.models import BridgeTenantBudget
from media_bridge_gateway.accounted_v2 import request_binding
from tests.control.integration.test_unlimited_budget import (  # noqa: F401
    PAGE_MICROS,
    TENANT,
    Gateway,
    add_page_price,
    database,
    gateway,
)
from tests.gateway.integration.test_image_input_limits import asset, image_bytes
from tests.gateway.integration.test_mcp_v2_prepare import v2_request

IMAGES = [asset(image_bytes("PNG", "red")), asset(image_bytes("JPEG", "green"))]


def test_two_images_are_quoted_and_settled_together(gateway: Gateway) -> None:  # noqa: F811
    add_page_price(gateway.database, datetime.now(UTC) + timedelta(minutes=10))

    prepared = gateway.prepare("pair", assets=IMAGES)

    assert prepared["state"] == "PREPARED"
    receipt = prepared["receipt"]["payload"]
    assert [attempt["state"] for attempt in receipt["attempts"]] == ["SETTLED", "SETTLED"]
    assert receipt["cap_micros"] == receipt["calculated_micros"] == 2 * PAGE_MICROS
    assert gateway.calls == ["ocr.test", "ocr.test"]
    with gateway.database.session() as session:
        budget = session.get(BridgeTenantBudget, TENANT)
        assert budget is not None
        assert (budget.spent_micros, budget.held_micros) == (2 * PAGE_MICROS, 0)


def test_single_image_binding_is_unchanged_for_existing_clients() -> None:
    binding = request_binding(InteropV2Request.model_validate(v2_request(assets=IMAGES[:1])))

    assert set(binding.model_dump(mode="json")) == {
        "request_digest",
        "trace_digest",
        "idempotency_digest",
        "asset_digest",
        "asset_bytes",
        "target_digest",
        "messages_digest",
        "policy_digest",
    }
    assert "sha256:" + binding.asset_digest == IMAGES[0]["digest"]


def test_several_images_are_bound_in_order() -> None:
    def bound(assets: list[dict[str, str]]) -> dict[str, object]:
        request = InteropV2Request.model_validate(v2_request(assets=assets))
        return request_binding(request).model_dump(mode="json")

    pair, swapped = bound(IMAGES), bound(IMAGES[::-1])

    assert pair["asset_count"] == 2
    assert pair["asset_digest"] == accounting_digest(
        [image["digest"].removeprefix("sha256:") for image in IMAGES]
    )
    assert pair["asset_digest"] != swapped["asset_digest"]
