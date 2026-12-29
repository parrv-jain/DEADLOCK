"""Alembic against real, disposable PostgreSQL databases."""

from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from disposable import disposable_database, migrate
from sqlalchemy import Engine, inspect, text

from app.config import get_settings
from app.db.base import Base
from app.db.models import OwnerRow, SessionRow
from app.db.session import Database, DatabaseStatus, build_engine

pytestmark = pytest.mark.db
TABLES = set(Base.metadata.tables)
LATE = datetime(2100, 1, 1, tzinfo=UTC)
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
        owner = OwnerRow(key_hash=bytes(32), expires_at=LATE)
        db.add(owner)
        db.flush()
        db.add(SessionRow(owner_id=owner.id, dataset="official", expires_at=LATE))

    with pytest.raises(RuntimeError, match="1 recovery sessions are stored"):
        migrate(empty, "0001")

    assert tables(empty) == TABLES | {"alembic_version"}
    with Database(empty).transaction() as db:
        assert db.query(SessionRow).count() == 1


def test_sessions_from_before_owners_keep_their_key(empty: Engine):
    """0003 changes a table that can already hold sessions. Up, down and up again."""
    migrate(empty, "0002")
    keys = {uuid4(): name.encode().ljust(32, b".") for name in ("first", "second", "third")}
    with empty.begin() as connection:
        for session_id, key_hash in keys.items():
            connection.execute(
                text(
                    "INSERT INTO recovery_sessions (id, access_key_hash, dataset, scenario_id)"
                    " VALUES (:id, :hash, 'synthetic', 'flood')"
                ),
                {"id": session_id, "hash": key_hash},
            )

    def stored(query: str) -> dict:
        with empty.connect() as connection:
            return {row[0]: bytes(row[1]) for row in connection.execute(text(query))}

    by_owner = (
        "SELECT s.id, o.key_hash FROM recovery_sessions s JOIN session_owners o ON o.id = owner_id"
        " WHERE s.expires_at > now() + interval '29 days' AND s.expires_at = o.expires_at"
    )
    migrate(empty, "head")
    assert stored(by_owner) == keys
    migrate(empty, "0002")
    assert stored("SELECT id, access_key_hash FROM recovery_sessions") == keys
    migrate(empty, "head")
    assert stored(by_owner) == keys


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
