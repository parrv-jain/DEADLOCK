"""Settings, safeguards and boundaries. Needs no database."""

import ast
import re
from pathlib import Path

import disposable
import pytest
from pydantic import ValidationError
from sqlalchemy import Text, make_url

import app
from app.config import BACKEND_DIR, Settings
from app.db.base import Base
from app.db.models import OwnerRow
from app.db.session import Database, DatabaseNotConfigured, DatabaseUnavailable, build_engine
from app.schemas.case import CaseState, ItemRecovered

ADDRESS = "postgresql+psycopg://someone:hunter2@localhost:5432/deadlock"


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize(
    "url",
    [
        "hunter2",
        "sqlite:///hunter2.db",
        "mysql://someone:hunter2@localhost/deadlock",
        "postgresql://someone:hunter2@ep-a-1-pooler.region.example/deadlock",
        "postgresql+psycopg://someone:hunter2@localhost",
        "postgresql+psycopg://someone:hunter2@localhost:notaport/deadlock",
    ],
)
def test_wrong_addresses_are_refused_without_showing_them(url: str):
    with pytest.raises(ValidationError) as error:
        settings(database_url=url)
    assert "hunter2" not in str(error.value)


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_an_address_can_be_pasted_as_the_host_shows_it(scheme: str):
    given = "://some%40one:p%2Fw@db.example/deadlock?channel_binding=require&sslmode=require"
    configured = settings(database_url=scheme + given).database_url
    assert configured.get_secret_value() == "postgresql+psycopg" + given
    engine = build_engine(configured.get_secret_value(), settings())
    _, options = engine.dialect.create_connect_args(engine.url)
    assert (options["user"], options["password"]) == ("some@one", "p/w")
    assert (options["sslmode"], options["channel_binding"]) == ("require", "require")


def test_limits_must_make_sense():
    for name in ("pool_size", "pool_timeout_seconds", "connect_timeout_seconds"):
        with pytest.raises(ValidationError):
            settings(**{f"database_{name}": 0})


def test_password_is_never_printed():
    configured = settings(database_url=ADDRESS)
    assert "hunter2" not in repr(configured) + str(configured.model_dump())
    engine = build_engine(ADDRESS, configured)
    assert "hunter2" not in repr(engine) + str(engine.url)


@pytest.mark.parametrize("url", [None, "", "  "])
def test_database_is_optional(url: str | None):
    assert settings(database_url=url).database_url is None
    with pytest.raises(DatabaseNotConfigured), Database(None).transaction():
        pass


def test_example_file_names_every_database_setting_and_no_secret():
    text = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
    ours = ("database_", "session")
    names = {name.upper() for name in Settings.model_fields if name.startswith(ours)}
    assert names <= set(re.findall(r"^([A-Z_]+)=", text, re.MULTILINE))
    assert re.search(r"^DATABASE_URL=.*:CHANGE_ME@", text, re.MULTILINE)
    assert re.search(r"^GEMINI_API_KEY=$", text, re.MULTILINE)


def test_unreachable_database_is_reported_without_its_address():
    configured = settings(database_connect_timeout_seconds=1)
    engine = build_engine("postgresql+psycopg://someone:hunter2@127.0.0.1:1/none", configured)
    with pytest.raises(DatabaseUnavailable) as error, Database(engine).transaction() as session:
        session.scalar(Base.metadata.tables["plans"].select())
    assert str(error.value) == "The database did not answer"


# Safeguards of the test database


@pytest.mark.parametrize(
    "name", ["deadlock", "postgres", "deadlock_test_", "deadlock_test_0123456789abcdef_x", None]
)
def test_only_disposable_databases_can_be_changed(name: str | None):
    with pytest.raises(RuntimeError, match="Refused"):
        disposable.refuse_unless_disposable(name)
    engine = build_engine(f"postgresql+psycopg://nobody@127.0.0.1:1/{name}", settings())
    with pytest.raises(RuntimeError, match="Refused"):
        disposable.migrate(engine, "base")


def test_database_tests_stay_on_this_computer():
    disposable.refuse_unless_local(make_url(ADDRESS))
    with pytest.raises(RuntimeError, match="Refused"):
        disposable.refuse_unless_local(make_url(ADDRESS.replace("localhost", "db.example.com")))


# Boundaries


def test_planning_and_extraction_know_nothing_of_the_database():
    root = Path(app.__file__).parent
    users = set()
    for file in root.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            modules = [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            modules += [name.name for name in node.names] if isinstance(node, ast.Import) else []
            if any(module.startswith("app.db") for module in modules):
                users.add(file.relative_to(root).as_posix())
    outside = {user for user in users if not user.startswith("db/")}
    assert outside == {
        "main.py",  # Closes the connections at the end.
        # Commands for whoever runs the server.
        "cleanup_sessions.py",
        "backup.py",
        "check_production.py",
        "api/health.py",
        "api/sessions.py",
        "services/recovery_sessions.py",
        "services/saved_cases.py",
        "storage_walkthrough.py",
    }


def test_every_address_is_known():
    """Everything under `sessions` needs a key: see test_sessions_api.py."""
    from app.main import app as api

    saved = "", "/{case_id}", "/{case_id}/plans", "/{case_id}/plans/{version}"
    assert set(api.openapi()["paths"]) == {
        *(f"/api/v1/sessions{path}" for path in saved),
        "/api/v1/sessions/key",
        "/api/v1/sessions/{case_id}/events",
        "/api/v1/sessions/{case_id}/history",
        *("/health", "/health/live", "/health/ready"),
        *(
            f"/api/v1/{name}"
            for name in (
                "health documents rules scenarios scenarios/{scenario_id} example-cases ai/status "
                "extract analyse plan replan"
            ).split()
        ),
    }


def test_there_is_no_column_for_free_text():
    """Every text column holds an ID, a hash or a fixed word. Adding one is a privacy decision."""
    text_columns = {
        f"{table.name}.{column.name}"
        for table in Base.metadata.tables.values()
        for column in table.columns
        if isinstance(column.type, Text)
    }
    assert text_columns == {
        "rule_catalogues.hash",
        "rule_catalogues.dataset",
        "recovery_sessions.dataset",
        "recovery_sessions.scenario_id",
        "recovery_sessions.incident",
        "plans.dataset",
        "plans.catalogue_hash",
        "plans.outcome",
        "plan_options.objective",
        "plan_actions.route_id",
        "plan_actions.item_id",
        "replanning_events.event_type",
    }
    assert {column.name for column in OwnerRow.__table__.columns} == {
        "id",
        "key_hash",
        "created_at",
        "expires_at",
    }


@pytest.mark.parametrize(
    "extra", [{"description": "My flat was flooded"}, {"aadhaar": "known"}, {"notes": "x"}]
)
def test_a_case_has_no_place_for_a_story(extra: dict):
    with pytest.raises(ValidationError):
        CaseState.model_validate({"mode": "demo", "scenario_id": "flood"} | extra)


@pytest.mark.parametrize("number", [999_999_999_999, 9_876_543_210])
def test_amounts_are_too_short_for_id_numbers(number: int):
    with pytest.raises(ValidationError):
        ItemRecovered(type="item_recovered", item="DOC_A", route="a", paid_paise=number)
