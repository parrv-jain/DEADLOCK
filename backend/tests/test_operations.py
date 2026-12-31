"""What an operator runs: cleaning up, the role of the server, backups. On real PostgreSQL.

Everything happens in databases and roles that these tests create and remove.
"""

import asyncio
import logging
import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from secrets import token_hex
from uuid import uuid4

import pytest
from disposable import _on_server, age, disposable_database, refuse_unless_disposable
from sqlalchemy import Engine, event, text

from app import backup, check_production, cleanup_sessions
from app.cleanup_sessions import clean, clean_regularly
from app.config import BACKEND_DIR, get_settings
from app.db.repository import CATALOGUES
from app.db.session import Database, DatabaseError, build_engine
from app.schemas.case import ItemFound, Preferences, RouteRefused
from app.services.catalogue import get_catalogue
from app.services.recovery_sessions import OwnerNotFound, RecoverySessions, SessionNotFound

pytestmark = pytest.mark.db
TABLES = ("session_owners", "recovery_sessions", "case_revisions", "plans", "plan_options",
          "plan_actions", "replanning_events", "rule_catalogues")  # fmt: skip


def rows(engine: Engine) -> dict[str, int]:
    with engine.connect() as connection:
        return {table: connection.scalar(text(f"SELECT count(*) FROM {table}")) for table in TABLES}


def save(database: Database, scenario: str = "flood", key: str | None = None):
    chosen = get_catalogue().scenario(scenario)
    return RecoverySessions(database, get_catalogue()).save(
        chosen.case(), Preferences(), access_key=key, request_id=uuid4()
    )


# Cleaning up


def test_unused_copies_of_rules_go_and_used_ones_stay(database: Database, engine: Engine):
    old, kept = save(database, "deadlock"), save(database, "flood")
    age(engine, 31, only=str(old.session.id))
    assert rows(engine)["rule_catalogues"] == 2
    # The case is gone. Its rules are still young, and another case may be about to use them.
    assert clean(database) == (1, 0, 0)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE rule_catalogues SET created_at = created_at - '2d'::interval")
        )
    assert clean(database) == (0, 0, 1)
    assert clean(database) == (0, 0, 0)  # Again, and nothing is left to do.
    assert rows(engine)["rule_catalogues"] == 1
    loaded = RecoverySessions(database, get_catalogue()).load(kept.session.id, kept.access_key)
    assert loaded.plan is not None and loaded.plan.check.is_current
    save(database, "deadlock")  # Stored anew when it is needed again.
    assert rows(engine)["rule_catalogues"] == 2


def test_rules_stay_while_somebody_saves(database: Database, engine: Engine):
    old = save(database, "deadlock")
    age(engine, 31, only=str(old.session.id))
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE rule_catalogues SET created_at = created_at - '2d'::interval")
        )
        connection.execute(text(f"SELECT pg_advisory_xact_lock_shared({CATALOGUES})"))
        assert clean(database) == (1, 0, 0)
    assert clean(database) == (0, 0, 1)


def test_overlapping_runs_share_the_work(database: Database, engine: Engine, monkeypatch):
    monkeypatch.setattr(cleanup_sessions, "BATCH", 1)
    key = save(database).access_key
    for _ in range(11):
        save(database, "deadlock", key)
    age(engine, 31)
    fresh = save(database)
    start = threading.Barrier(4)

    def run(_: int) -> tuple[int, int, int]:
        start.wait()
        return clean(database)

    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(run, range(4)))
    # Rows that another run holds are left to it, so together they delete each one once.
    assert sum(cases for cases, _, _ in done) == 12
    assert sum(browsers for _, browsers, _ in done) == 1
    left = rows(engine)
    assert (left["recovery_sessions"], left["session_owners"], left["plans"]) == (1, 1, 1)
    assert RecoverySessions(database, get_catalogue()).load(fresh.session.id, fresh.access_key)


def test_the_server_cleans_up_by_itself_and_survives_failures(caplog: pytest.LogCaptureFixture):
    caplog.set_level(logging.INFO, "deadlock.cleanup")
    pauses = []

    async def story(database: object) -> None:
        async def pause(seconds: float) -> None:
            pauses.append(seconds)
            if len(pauses) == 2:
                raise asyncio.CancelledError

        original, asyncio.sleep = asyncio.sleep, pause
        try:
            await clean_regularly(database, 24)
        except asyncio.CancelledError:
            pass
        finally:
            asyncio.sleep = original

    class Down:
        def transaction(self):
            raise DatabaseError("OperationalError 57P01")

    asyncio.run(story(Down()))
    assert pauses == [900, 900]  # Tries again soon, instead of a day later.
    assert "not done: OperationalError 57P01" in caplog.text


def test_cleaning_up_writes_how_much_and_nothing_else(
    database: Database, engine: Engine, caplog: pytest.LogCaptureFixture, monkeypatch
):
    caplog.set_level(logging.INFO, "deadlock.cleanup")
    saved = save(database)
    age(engine, 31)

    async def stop(_: float) -> None:
        raise asyncio.CancelledError

    monkeypatch.setattr(cleanup_sessions.asyncio, "sleep", stop)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(clean_regularly(database, 24))
    assert caplog.messages == ["deleted cases=1 browsers=1 rule_copies=0"]
    assert str(saved.session.id) not in caplog.text


# The role of the server


@pytest.fixture
def limited(engine: Engine) -> Iterator[Database]:
    """A connection with only the rights of ops/database_roles.sql."""
    refuse_unless_disposable(engine.url.database)
    role = f"deadlock_test_{token_hex(8)}"
    refuse_unless_disposable(role)
    script = (BACKEND_DIR / "ops" / "database_roles.sql").read_text(encoding="utf-8")
    _on_server(engine.url, f'CREATE ROLE "{role}" NOLOGIN')
    own = build_engine(engine.url.render_as_string(hide_password=False), get_settings())
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(script.replace(':"app_role"', f'"{role}"'))

        @event.listens_for(own, "connect")
        def become(connection, _) -> None:
            connection.execute(f'SET ROLE "{role}"')
            connection.commit()

        yield Database(own)
    finally:
        own.dispose()
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP OWNED BY "{role}"')
        _on_server(engine.url, f'DROP ROLE "{role}"')


def test_the_server_needs_no_more_rights_than_it_gets(limited: Database, engine: Engine):
    sessions = RecoverySessions(limited, get_catalogue())
    saved = save(limited)
    case, key = saved.session.id, saved.access_key
    refusal = RouteRefused(type="route_refused", route="birth_record_express")
    sessions.record_event(case, key, refusal, based_on=1, request_id=uuid4())
    found = ItemFound(type="item_found", item="EX_NEIGHBOUR_STATEMENT")
    sessions.record_event(case, key, found, based_on=2, request_id=uuid4())
    assert len(sessions.history(case, key).plans) == 3
    current = sessions.load(case, key).revision
    changed = current.case.model_copy(update={"goals": current.case.goals[:1]})
    sessions.update_case(case, key, changed, current.preferences, based_on=current.number)
    assert sessions.make_plan(case, key).version == 4
    assert limited.status() == "ok"
    second = save(limited, "deadlock", key)
    sessions.delete(second.session.id, key)
    with pytest.raises(SessionNotFound):
        sessions.load(second.session.id, key)
    age(engine, 31)
    assert clean(limited)[:2] == (1, 1)  # History goes with its case, without a right to delete it.
    with pytest.raises(OwnerNotFound):
        sessions.load(case, key)
    assert rows(engine)["plan_actions"] == 0


@pytest.mark.parametrize(
    "forbidden",
    [
        "UPDATE plans SET outcome = 'complete'",
        "UPDATE rule_catalogues SET content = '{}'",
        "UPDATE replanning_events SET event_type = 'x'",
        "DELETE FROM case_revisions",
        "TRUNCATE recovery_sessions CASCADE",
        "DROP TABLE plans",
        "ALTER TABLE plans ADD COLUMN x int",
        "CREATE TABLE x (y int)",
        "UPDATE alembic_version SET version_num = '0001'",
        "COPY plans TO PROGRAM 'whoami'",
    ],
)
def test_the_role_cannot_change_history_or_tables(limited: Database, forbidden: str):
    with pytest.raises(DatabaseError, match="42501"), limited.transaction() as db:
        db.execute(text(forbidden))


def test_the_check_before_deployment_examines_the_role(limited: Database, database: Database):
    settings = get_settings()

    def found(which: Database) -> str:
        return "\n".join(f.text for f in check_production.check_database(settings, which) if f.must)

    assert "administrator" in found(database) and "database_roles.sql" in found(database)
    # Everything else is as it should be on the server that these tests use.
    assert found(limited) == ""
    verified = [f.text for f in check_production.check_database(settings, limited)]
    assert any("neither tables nor old plans" in text for text in verified)


def test_the_script_makes_a_role_that_the_server_can_use(engine: Engine, folder: Path):
    """`folder` skips this where PostgreSQL's own programs are missing."""
    role, password = f"deadlock_test_{token_hex(8)}", token_hex(32)
    refuse_unless_disposable(role)
    url = engine.url

    def run(secret: str | None) -> subprocess.CompletedProcess[str]:
        own = {"PGPASSWORD": url.password or ""} | ({"APP_PASSWORD": secret} if secret else {})
        script = str(BACKEND_DIR / "ops" / "app_role.sql")
        command = [
            backup._find("psql"), "--no-psqlrc", "-h", url.host, "-p", str(url.port or 5432),
            "-U", url.username, "-d", url.database, "-v", f"app_role={role}", "-f", script,
        ]  # fmt: skip
        return subprocess.run(command, env=os.environ | own, capture_output=True, text=True)

    try:
        assert run(None).returncode != 0
        for secret in ("an-earlier-one", password):  # Again, with a new password.
            done = run(secret)
            assert done.returncode == 0, done.stderr
            assert secret not in done.stdout + done.stderr
        address = url.set(username=role, password=password).render_as_string(hide_password=False)
        own = build_engine(address, get_settings())
        try:
            server = Database(own)
            assert save(server).session.id
            with pytest.raises(DatabaseError, match="42501"), server.transaction() as db:
                db.execute(text("UPDATE plans SET outcome = 'complete'"))
        finally:
            own.dispose()
    finally:
        with engine.begin() as connection:
            if connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": role}):
                connection.exec_driver_sql(f'DROP OWNED BY "{role}"')
                connection.exec_driver_sql(f'DROP ROLE "{role}"')


def test_the_script_works_for_an_owner_who_is_no_administrator(engine: Engine, folder: Path):
    """As at hosts of databases. Here the owner may create roles, and owns only an empty schema."""
    owner, role = (f"deadlock_test_{token_hex(8)}" for _ in range(2))
    secret, url = token_hex(32), engine.url
    script = str(BACKEND_DIR / "ops" / "app_role.sql")
    command = [
        backup._find("psql"), "--no-psqlrc", "-h", url.host, "-p", str(url.port or 5432),
        "-U", owner, "-d", url.database, "-v", f"app_role={role}", "-f", script,
    ]  # fmt: skip
    own = {"PGPASSWORD": secret, "APP_PASSWORD": token_hex(32)}

    def state() -> tuple[bool, bool] | None:
        found = "SELECT rolcanlogin, rolsuper OR rolcreaterole FROM pg_roles WHERE rolname = :r"
        with engine.connect() as connection:
            row = connection.execute(text(found), {"r": role}).one_or_none()
        return tuple(row) if row else None

    def run() -> subprocess.CompletedProcess[str]:
        return subprocess.run(command, env=os.environ | own, capture_output=True, text=True)

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE \"{owner}\" LOGIN CREATEROLE CREATEDB PASSWORD '{secret}'"
            )
        run()  # The tables belong to somebody else, so it cannot finish. The role comes first.
        assert state() == (True, False)
        with engine.begin() as connection:
            connection.exec_driver_sql(f'ALTER ROLE "{role}" CREATEROLE')
        refused = run()
        assert refused.returncode != 0 and "must not have" in refused.stderr
    finally:
        with engine.begin() as connection:
            for name in (role, owner):
                connection.exec_driver_sql(f'DROP ROLE IF EXISTS "{name}"')


# Backups


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    try:
        backup._find("pg_dump")
    except backup.BackupError:
        pytest.skip("pg_dump is not installed")
    return tmp_path / "backups"


def restored_databases(engine: Engine) -> list[str]:
    with engine.connect() as connection:
        found = "SELECT datname FROM pg_database WHERE datname LIKE 'deadlock_restore_%'"
        return list(connection.scalars(text(found)))


def test_a_backup_brings_everything_back(database: Database, engine: Engine, folder: Path):
    sessions = RecoverySessions(database, get_catalogue())
    saved = save(database)
    refusal = RouteRefused(type="route_refused", route="birth_record_express")
    sessions.record_event(
        saved.session.id, saved.access_key, refusal, based_on=1, request_id=uuid4()
    )
    before, was = rows(engine), sessions.load(saved.session.id, saved.access_key)
    file = backup.create(engine.url, folder)
    assert backup.FILE_NAME.fullmatch(file.name) and [file] == list(folder.iterdir())
    assert saved.access_key.encode() not in file.read_bytes()

    sessions.delete(saved.session.id, saved.access_key)  # The disaster.
    others = restored_databases(engine)
    assert backup.verify(engine.url, file) == before
    assert restored_databases(engine) == others  # The trial leaves nothing behind.

    name = f"deadlock_test_{token_hex(8)}"
    refuse_unless_disposable(name)
    try:
        assert backup.restore(engine.url, file, name) == before
        address = engine.url.set(database=name).render_as_string(hide_password=False)
        again = build_engine(address, get_settings())
        try:
            reopened = RecoverySessions(Database(again), get_catalogue())
            assert reopened.load(saved.session.id, saved.access_key) == was
            # What expired while the backup lay there goes with the next clean-up.
            age(again, 31)
            assert clean(Database(again))[:2] == (1, 1)
        finally:
            again.dispose()
        with pytest.raises(backup.BackupError, match="exists already"):
            backup.restore(engine.url, file, name)
    finally:
        _on_server(engine.url, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def test_the_commands_work_in_a_process_of_their_own(engine: Engine, folder: Path):
    """There, nothing has been imported by other tests."""
    address = engine.url.render_as_string(hide_password=False)

    def run(*arguments: str) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, "-m", *arguments]
        own = os.environ | {"DATABASE_URL": address}
        return subprocess.run(command, cwd=BACKEND_DIR, env=own, capture_output=True, text=True)

    created = run("app.backup", "create", "--folder", str(folder))
    assert created.returncode == 0, created.stderr
    (file,) = folder.iterdir()
    verified = run("app.backup", "verify", str(file))
    assert verified.stdout.strip() == "Can be restored: 0 cases, 0 plans", verified.stderr
    refused = run("app.backup", "restore", str(file), "--into", engine.url.database or "")
    assert refused.returncode == 1 and "exists already" in refused.stderr
    assert run("app.cleanup_sessions").stdout.startswith("Deleted: 0 cases")
    checked = run("app.check_production")
    assert checked.returncode == 1 and "administrator" in checked.stdout
    for answer in (created, verified, refused, checked):
        assert address not in answer.stdout + answer.stderr


def test_a_damaged_backup_is_noticed(database: Database, engine: Engine, folder: Path):
    save(database)
    file = backup.create(engine.url, folder)
    content = file.read_bytes()
    file.write_bytes(content[: len(content) // 2])
    with pytest.raises(backup.BackupError, match="pg_restore failed"):
        backup.verify(engine.url, file)
    assert restored_databases(engine) == []


def test_a_failed_backup_leaves_no_file(engine: Engine, folder: Path):
    with pytest.raises(backup.BackupError) as error:
        backup.create(engine.url.set(password="wrong-password", port=1), folder)
    assert "wrong-password" not in str(error.value)
    assert list(folder.iterdir()) == []


def test_a_backup_never_lands_in_the_project(engine: Engine):
    with pytest.raises(backup.BackupError, match="outside the project"):
        backup.create(engine.url, BACKEND_DIR.parent / "backups")
    assert not (BACKEND_DIR.parent / "backups").exists()


def test_a_restore_never_touches_an_existing_database(engine: Engine, folder: Path):
    with disposable_database() as other:
        file = backup.create(engine.url, folder)
        for name in (other.database, "postgres", 'x"; DROP DATABASE y', "", "Deadlock"):
            with pytest.raises(backup.BackupError):
                backup.restore(engine.url, file, name)


def test_old_backups_go_but_never_the_last_one(folder: Path):
    folder.mkdir()
    now = datetime(2026, 12, 29, tzinfo=UTC)
    names = {}
    for days in (0, 3, 8, 30):
        encrypted = ".age" if days in (3, 30) else ""
        when = (now - timedelta(days=days)).strftime(backup.TIME)
        names[days] = f"deadlock-{when}.dump{encrypted}"
        (folder / names[days]).touch()
    (folder / "holiday.dump").touch()  # Not ours.
    assert {path.name for path in backup.prune(folder, 7, now)} == {names[8], names[30]}
    assert {path.name for path in folder.iterdir()} == {names[0], names[3], "holiday.dump"}
    assert backup.prune(folder, 7, now + timedelta(days=99)) == [folder / names[3]]
    assert (folder / names[0]).exists()
