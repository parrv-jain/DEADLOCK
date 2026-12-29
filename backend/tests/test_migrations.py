"""Alembic against real, disposable PostgreSQL databases."""

from collections.abc import Iterator

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from disposable import disposable_database, migrate
from sqlalchemy import Engine, inspect, text

from app.config import get_settings
from app.db.base import Base
from app.db.models import SessionRow
from app.db.session import Database, DatabaseStatus, build_engine

pytestmark = pytest.mark.db
TABLES = set(Base.metadata.tables)
# Every constraint and index as PostgreSQL understands it.
DEFINITIONS = text("""
    SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint
    WHERE connamespace = 'public'::regnamespace AND conrelid::regclass::text <> 'alembic_version'
    UNION ALL
    SELECT tablename, indexname, indexdef FROM pg_indexes
    WHERE schemaname = 'public' AND tablename <> 'alembic_version'
""")


@pytest.fixture
def empty() -> Iterator[Engine]:
    with disposable_database() as url:
        engine = build_engine(url.render_as_string(hide_password=False), get_settings())
        yield engine
        engine.dispose()


def tables(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def test_upgrade_downgrade_and_upgrade_again(empty: Engine):
    database = Database(empty)
    assert database.status() is DatabaseStatus.NEEDS_MIGRATION

    migrate(empty, "head")
    assert tables(empty) == TABLES | {"alembic_version"}
    assert database.status() is DatabaseStatus.OK

    migrate(empty, "0001")
    assert tables(empty) == {"alembic_version"}
    assert database.status() is DatabaseStatus.NEEDS_MIGRATION

    migrate(empty, "head")
    assert tables(empty) == TABLES | {"alembic_version"}


def test_downgrade_refuses_to_delete_stored_sessions(empty: Engine):
    migrate(empty, "head")
    with Database(empty).transaction() as db:
        db.add(SessionRow(access_key_hash=bytes(32), dataset="official"))

    with pytest.raises(RuntimeError, match="1 recovery sessions are stored"):
        migrate(empty, "0001")

    assert tables(empty) == TABLES | {"alembic_version"}
    with Database(empty).transaction() as db:
        assert db.query(SessionRow).count() == 1


def test_migrations_build_exactly_the_models(empty: Engine):
    """Alembic does not compare check constraints, so PostgreSQL's own definitions are."""

    def definitions() -> set[tuple]:
        with empty.connect() as connection:
            return set(map(tuple, connection.execute(DEFINITIONS)))

    migrate(empty, "head")
    with empty.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    from_migrations = definitions()
    migrate(empty, "0001")
    Base.metadata.create_all(empty)  # Only here, to compare. The app never does this.

    assert definitions() == from_migrations
    assert len(from_migrations) > 40
