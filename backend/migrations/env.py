"""Run by Alembic. Uses DATABASE_URL, or the connection that a test passes in."""

from alembic import context
from sqlalchemy import Connection, NullPool, create_engine

import app.db.models  # noqa: F401  Registers the tables.
from app.config import get_settings
from app.db.base import Base


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


def connect() -> None:
    settings = get_settings()
    if settings.database_url is None:
        raise SystemExit("DATABASE_URL is not set in backend/.env")
    # No limit on statements, unlike in the app: changing a large table can take a while. Waiting
    # for a lock is limited, because everyone else would queue up behind the migration.
    engine = create_engine(
        settings.database_url.get_secret_value(),
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={
            "connect_timeout": settings.database_connect_timeout_seconds,
            "application_name": "deadlock-migration",
            "options": "-c timezone=UTC -c lock_timeout=10000",
        },
    )
    with engine.connect() as connection:
        migrate(connection)


given = context.config.attributes.get("connection")
if given is None:
    connect()
else:
    migrate(given)
