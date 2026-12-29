"""No test may reach the AI service or change the configured database, despite backend/.env."""

from collections.abc import Iterator

import pytest
from disposable import disposable_database, migrate, wipe
from sqlalchemy import Engine

from app.api.traffic import Traffic, get_traffic
from app.config import get_settings
from app.db.base import Base
from app.db.session import Database, build_engine
from app.extraction.limits import Limits
from app.main import app
from app.services.extraction import Assistant, get_assistant


@pytest.fixture(autouse=True)
def no_ai_service():
    without_key = Assistant(True, None, Limits(per_minute=1000, at_once=10), 2_000)
    app.dependency_overrides[get_assistant] = lambda: without_key
    yield
    app.dependency_overrides.pop(get_assistant, None)


@pytest.fixture(autouse=True)
def no_traffic_limits():
    """All tests share one address and one minute. test_traffic.py tests the limits."""
    many = {"reads_per_minute": 10**6, "plans_per_minute": 10**6, "changes_per_hour": 10**6,
            "ai_requests_per_client_minute": 10**6, "ai_requests_per_client_day": 10**6,
            "ai_max_concurrent": 10}  # fmt: skip
    unlimited = Traffic(get_settings().model_copy(update=many))
    app.dependency_overrides[get_traffic] = lambda: unlimited
    yield
    app.dependency_overrides.pop(get_traffic, None)


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    with disposable_database() as url:
        engine = build_engine(url.render_as_string(hide_password=False), get_settings())
        migrate(engine, "head")
        yield engine
        engine.dispose()


@pytest.fixture
def engine(migrated_engine: Engine) -> Iterator[Engine]:
    """Real PostgreSQL with empty tables. Only for tests marked `db`."""
    yield migrated_engine
    wipe(migrated_engine, list(Base.metadata.tables))


@pytest.fixture
def database(engine: Engine) -> Database:
    return Database(engine)
