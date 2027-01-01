"""PostgreSQL transaction boundary for the Control Plane."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.orm import Session, sessionmaker

# Without these the driver waits 130 seconds to connect, and the system up to about
# 15 minutes for a server that vanished, or hours if it had already taken the query.
# The database URL may set other values.
_CONNECTION_LIMITS = {
    "connect_timeout": 5,
    "tcp_user_timeout": 5000,
    "keepalives_idle": 5,
    "keepalives_interval": 2,
}


class Database:
    """Own a PostgreSQL engine and short-lived sessions."""

    def __init__(self, database_url: str) -> None:
        if not database_url.startswith("postgresql+psycopg://"):
            raise ValueError("Control Plane requires PostgreSQL through psycopg")
        chosen = make_url(database_url).query
        self.engine: Engine = create_engine(
            database_url,
            connect_args={
                name: value for name, value in _CONNECTION_LIMITS.items() if name not in chosen
            },
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
        )
        self._sessions = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            autoflush=False,
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._sessions()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    def close(self) -> None:
        self.engine.dispose()
