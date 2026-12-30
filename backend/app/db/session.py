"""The connection to PostgreSQL. SQLAlchemy errors never leave this module.

Their text can contain values from a case, and PostgreSQL adds the whole failing row. Callers get
an error of this module instead, which names only its kind.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from enum import StrEnum
from functools import lru_cache

from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR, Settings, get_settings


class DatabaseError(Exception):
    """Nothing was saved, unless the connection broke during the commit itself."""


class DatabaseUnavailable(DatabaseError):
    """No connection, or no answer in time. Trying again later can help."""


class DatabaseNotConfigured(DatabaseUnavailable):
    pass


class DatabaseStatus(StrEnum):
    OK = "ok"
    NOT_CONFIGURED = "not_configured"
    UNAVAILABLE = "unavailable"
    NEEDS_MIGRATION = "needs_migration"  # The tables belong to another version of the app.


def build_engine(url: str, settings: Settings) -> Engine:
    """Opens no connection yet."""
    timeout = settings.database_statement_timeout_seconds * 1000
    options = {
        "timezone": "UTC",
        "statement_timeout": timeout,
        "lock_timeout": timeout,
        "idle_in_transaction_session_timeout": 3 * timeout,
    }
    return create_engine(
        url,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_pre_ping=True,  # Replaces connections that a restart of PostgreSQL has closed.
        hide_parameters=True,
        connect_args={
            "connect_timeout": settings.database_connect_timeout_seconds,
            "application_name": "deadlock",
            "options": " ".join(f"-c {name}={value}" for name, value in options.items()),
        },
    )


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    if settings.database_url is None:
        raise DatabaseNotConfigured("DATABASE_URL is not set")
    return build_engine(settings.database_url.get_secret_value(), settings)


class Database:
    def __init__(self, engine: Engine | None) -> None:
        """Without an engine, everything reports that no database is configured."""
        self._engine = engine

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        """Saves everything at the end, or nothing if anything fails.

        Keep it short: never plan or call another service inside.
        """
        if self._engine is None:
            raise DatabaseNotConfigured("DATABASE_URL is not set")
        try:
            with Session(self._engine, expire_on_commit=False) as session, session.begin():
                yield session
        except (OperationalError, InterfaceError, PoolTimeoutError):
            raise DatabaseUnavailable("The database did not answer") from None
        except SQLAlchemyError as error:
            raise DatabaseError(_kind(error)) from None

    def status(self) -> DatabaseStatus:
        try:
            with self.transaction() as session:
                revision = MigrationContext.configure(session.connection()).get_current_revision()
        except DatabaseNotConfigured:
            return DatabaseStatus.NOT_CONFIGURED
        except DatabaseError:
            return DatabaseStatus.UNAVAILABLE
        current = revision == _newest_revision()
        return DatabaseStatus.OK if current else DatabaseStatus.NEEDS_MIGRATION

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()


def get_database() -> Database:
    try:
        return Database(get_engine())
    except DatabaseNotConfigured:
        return Database(None)


@lru_cache
def _newest_revision() -> str | None:
    return ScriptDirectory(str(BACKEND_DIR / "migrations")).get_current_head()


def _kind(error: SQLAlchemyError) -> str:
    """For example `IntegrityError 23503`: enough to look up, without any stored value."""
    code = getattr(error.orig, "sqlstate", None) if isinstance(error, DBAPIError) else None
    return f"{type(error).__name__} {code}" if code else type(error).__name__
