"""Loopback interop v2 Bridge with fake OCR and vision, for consumer verification only.

The test credential is read from stdin so it never appears in arguments or output.
Nothing here calls a real backend, and it binds 127.0.0.1 exclusively.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from media_bridge.preparation_v2 import V2Settings  # noqa: E402
from media_bridge_gateway.app import build_gateway_app  # noqa: E402
from media_bridge_gateway.rate_limit import CredentialRouteRateLimiter  # noqa: E402
from tests.gateway.helpers import build_test_runtime  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--region", default="KR")
    parser.add_argument("--security-grade", default="INTERNAL")
    arguments = parser.parse_args()
    credential = sys.stdin.readline().strip()
    if not credential.startswith("mbc_") or "." not in credential:
        parser.error("stdin must provide a test credential shaped mbc_<selector>.<value>")

    with tempfile.TemporaryDirectory() as directory:
        runtime, _downstream, asset_store = build_test_runtime(
            Path(directory), raw_credential=credential
        )
        app = build_gateway_app(
            runtime=runtime,
            asset_store=asset_store,
            rate_limiter=CredentialRouteRateLimiter(
                capacity=100, refill_per_second=100, max_keys=100, idle_ttl_seconds=60
            ),
            v2_settings=V2Settings(arguments.region, arguments.security_grade),
        )
        uvicorn.run(
            app, host="127.0.0.1", port=arguments.port, log_level="warning", access_log=False
        )


if __name__ == "__main__":
    main()
