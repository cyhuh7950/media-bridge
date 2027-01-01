"""A database that stops answering must not hold a request for minutes."""

from __future__ import annotations

import socket
import threading
import time
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from media_bridge_control.db import Database


def connect_options(url: str) -> dict[str, Any]:
    """Return what the driver would be given, without connecting."""

    database = Database(url)
    seen: dict[str, Any] = {}

    @event.listens_for(database.engine, "do_connect")
    def capture(_dialect: object, _record: object, _args: object, options: dict[str, Any]) -> None:
        seen.update(options)
        raise RuntimeError("captured")

    with pytest.raises(RuntimeError, match="captured"):
        database.engine.connect()
    database.close()
    return seen


def test_connecting_to_a_silent_database_gives_up_quickly() -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        port = silent.getsockname()[1]
        database = Database(f"postgresql+psycopg://user:unused@127.0.0.1:{port}/none")
        outcome: list[BaseException | float] = []

        def connect() -> None:
            started = time.monotonic()
            try:
                database.engine.connect()
            except BaseException as error:
                outcome.extend([error, time.monotonic() - started])

        attempt = threading.Thread(target=connect, daemon=True)
        attempt.start()
        attempt.join(timeout=10)
        assert outcome, "still waiting for the database after 10 seconds"
        assert isinstance(outcome[0], OperationalError)
        database.close()


def test_driver_is_told_to_give_up_on_a_vanished_database() -> None:
    options = connect_options("postgresql+psycopg://user:unused@db/none")
    assert int(options["connect_timeout"]) == 5
    assert int(options["tcp_user_timeout"]) == 5000
    # A server that vanishes after taking the query leaves nothing unacknowledged to time.
    assert int(options["keepalives_idle"]) == 5
    assert int(options["keepalives_interval"]) == 2


def test_the_database_url_can_choose_other_limits() -> None:
    options = connect_options(
        "postgresql+psycopg://user:unused@db/none?connect_timeout=20&tcp_user_timeout=30000"
    )
    assert int(options["connect_timeout"]) == 20
    assert int(options["tcp_user_timeout"]) == 30000
