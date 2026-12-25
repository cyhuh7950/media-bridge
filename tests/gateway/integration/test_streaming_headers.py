"""A proxy in front of the gateway must pass streamed text on as it arrives."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.gateway.integration.test_direct_media_policy import GLOBAL, gateway, send


@pytest.mark.parametrize("route", ["/v1/chat/completions", "/v1/responses"])
def test_streamed_answers_ask_the_proxy_not_to_buffer(tmp_path: Path, route: str) -> None:
    with gateway(tmp_path, GLOBAL) as (client, _calls, downstream):
        downstream.stream_release.set()
        response = send(client, route, [], image=False, stream=True)

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"


def test_plain_answers_keep_the_proxy_default(tmp_path: Path) -> None:
    with gateway(tmp_path, GLOBAL) as (client, _calls, _downstream):
        response = send(client, "/v1/responses", [], image=False)

    assert response.status_code == 200, response.text
    assert "x-accel-buffering" not in response.headers
