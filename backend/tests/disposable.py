"""A PostgreSQL database that exists only for one test run.

It is created on the configured server under a new random name, and dropped at the end. The
configured database itself is never opened, so no test can harm it. If a run is killed, its
`deadlock_test_...` database can stay behind; it is safe to drop by hand.
"""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from secrets import token_hex

import pytest
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import (
    URL,
    Engine,
    NullPool,
    create_engine,
    make_url,
    text,
)

from app.config import BACKEND_DIR, get_settings

NAME = re.compile(r"deadlock_test_[0-9a-f]{16}")
LOCAL = {"localhost", "127.0.0.1", "::1"}


def refuse_unless_disposable(name: str | None) -> None:
    if not NAME.fullmatch(name or ""):
        raise RuntimeError("Refused: this is not a disposable test database")


def refuse_unless_local(url: URL) -> None:
    if url.host not in LOCAL:
        raise RuntimeError("Refused: database tests run only against this computer")


@contextmanager
def disposable_database() -> Iterator[URL]:
    configured = get_settings().database_url
    if configured is None:
        pytest.fail('DATABASE_URL is not set. Without a database, run: pytest -m "not db"')
    server = make_url(configured.get_secret_value())
    refuse_unless_local(server)
    name = f"deadlock_test_{token_hex(8)}"
    _on_server(server, f'CREATE DATABASE "{name}"')  # Fails if it exists, so it is always new.
    try:
        yield server.set(database=name)
    finally:
        refuse_unless_disposable(name)
        _on_server(server, f'DROP DATABASE "{name}" WITH (FORCE)')


def migrate(engine: Engine, revision: str) -> None:
    refuse_unless_disposable(engine.url.database)
    config = Config(BACKEND_DIR / "alembic.ini")
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        current = MigrationContext.configure(connection).get_current_revision() or "base"
        connection.rollback()  # Ends the transaction of the question. Alembic starts its own.
        moves_up = _place(revision) > _place(current)
        (command.upgrade if moves_up else command.downgrade)(config, revision)


def _place(revision: str) -> int:
    """Ours are numbered in order."""
    return int({"base": "0", "head": "9999"}.get(revision, revision))


def wipe(engine: Engine, tables: list[str]) -> None:
    with engine.begin() as connection:
        # Asks the server, not the address, which database this really is.
        refuse_unless_disposable(connection.scalar(text("SELECT current_database()")))
        connection.execute(text(f"TRUNCATE {', '.join(tables)}"))


def age(engine: Engine, days: int, only: str | None = None) -> None:
    """As if the given number of days had passed without a visit to a case, or to all."""
    shift = {"by": timedelta(days=days)}
    with engine.begin() as connection:
        refuse_unless_disposable(connection.scalar(text("SELECT current_database()")))
        connection.execute(
            text(
                "UPDATE recovery_sessions SET created_at = created_at - :by,"
                " updated_at = updated_at - :by, last_active_at = last_active_at - :by,"
                " expires_at = expires_at - :by" + (" WHERE id = :id" if only else "")
            ),
            shift | ({"id": only} if only else {}),
        )
        if only is None:
            owners = "UPDATE session_owners SET expires_at = expires_at - :by"
            connection.execute(text(owners), shift)


def interrupt(url: URL, interrupted: bool) -> None:
    """Closes every connection to one disposable database and refuses new ones, or lets them in.

    The server itself and its other databases are not touched.
    """
    refuse_unless_disposable(url.database)
    allowed = "false" if interrupted else "true"
    _on_server(url, f'ALTER DATABASE "{url.database}" ALLOW_CONNECTIONS {allowed}')
    if interrupted:
        close = "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{}'"
        _on_server(url, close.format(url.database))


def _on_server(server: URL, statement: str) -> None:
    """Runs in the maintenance database `postgres`, which every server has."""
    engine = create_engine(
        server.set(database="postgres"),
        poolclass=NullPool,
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 5},
    )
    with engine.connect() as connection:
        connection.execute(text(statement))
