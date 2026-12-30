import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.config import get_settings
from app.db.session import Database, build_engine, get_database
from app.main import app


def health_with(database: Database) -> tuple[int, dict]:
    app.dependency_overrides[get_database] = lambda: database
    try:
        response = TestClient(app).get("/health")
    finally:
        app.dependency_overrides.pop(get_database)
    return response.status_code, response.json()


@pytest.mark.db
def test_health_ok_with_real_database(database: Database):
    assert health_with(database) == (200, {"status": "ok", "database": "ok"})


@pytest.mark.db
def test_health_reports_tables_of_another_version(engine: Engine):
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = '0001'"))
    try:
        answer = health_with(Database(engine))
    finally:
        with engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num = '0003'"))
    assert answer == (503, {"status": "degraded", "database": "needs_migration"})


def test_health_reports_unavailable_database():
    settings = get_settings().model_copy(update={"database_connect_timeout_seconds": 1})
    engine = build_engine("postgresql+psycopg://nobody@127.0.0.1:1/none", settings)

    assert health_with(Database(engine)) == (
        503,
        {"status": "degraded", "database": "unavailable"},
    )


def test_health_reports_missing_configuration():
    assert health_with(Database(None)) == (
        503,
        {"status": "degraded", "database": "not_configured"},
    )
