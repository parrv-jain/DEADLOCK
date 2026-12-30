"""Back up the saved cases, and prove that a backup can be restored. Uses PostgreSQL's own tools.

    python -m app.backup create  --folder D:/backups     one new file
    python -m app.backup verify  FILE                    restores it into a database that is
                                                         created for this and dropped afterwards
    python -m app.backup restore FILE --into NAME        only into a database that does not exist
    python -m app.backup prune   --folder D:/backups --days 7

It never changes an existing database. A backup contains everything that people saved, so encrypt
it before it leaves this computer: see docs/DEPLOYMENT.md. The database role needs the right to
create databases for `verify` and `restore`, so do not use the role of the server for them.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from secrets import token_hex

from sqlalchemy import URL, Engine, NullPool, create_engine, make_url, text

from app.config import BACKEND_DIR, get_settings
from app.db.models import Base
from app.db.session import Database, DatabaseStatus

PROJECT = BACKEND_DIR.parent
FILE_NAME = re.compile(r"deadlock-(\d{8}T\d{6}Z)\.dump(\.age)?")
DATABASE_NAME = re.compile(r"[a-z][a-z0-9_]{0,62}")
TIME = "%Y%m%dT%H%M%SZ"


class BackupError(Exception):
    pass


def create(server: URL, folder: Path, now: datetime | None = None) -> Path:
    folder = folder.resolve()
    if folder.is_relative_to(PROJECT):
        raise BackupError("Choose a folder outside the project, so that no backup is committed")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"deadlock-{(now or datetime.now(UTC)).strftime(TIME)}.dump"
    unfinished = target.with_suffix(".unfinished")
    try:
        # Created here first, so that nobody else on this computer can read it at any moment.
        os.close(os.open(unfinished, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        _run("pg_dump", server, "--format=custom", "--no-owner", "--no-privileges",
             f"--file={unfinished}", server.database or "")  # fmt: skip
        _run("pg_restore", server, "--list", str(unfinished))  # Readable at all?
        unfinished.rename(target)
    finally:
        unfinished.unlink(missing_ok=True)
    return target


def restore(server: URL, file: Path, name: str) -> dict[str, int]:
    """Into a new database. Returns how many rows each table has."""
    if not DATABASE_NAME.fullmatch(name):
        raise BackupError("Use small letters, digits and underscores for the name")
    if not file.is_file():
        raise BackupError(f"There is no file {file.name}")
    with _administrator(server) as connection:
        taken = connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name})
        if taken:
            raise BackupError(f"A database {name} exists already. Nothing was changed")
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    _run("pg_restore", server, "--no-owner", "--no-privileges", "--exit-on-error",
         "--single-transaction", f"--dbname={name}", str(file))  # fmt: skip
    return count_rows(server.set(database=name))


def verify(server: URL, file: Path) -> dict[str, int]:
    """Whether the file really brings everything back, in tables that this version can use."""
    name = f"deadlock_restore_{token_hex(8)}"
    try:
        rows = restore(server, file, name)
        engine = _engine(server.set(database=name))
        try:
            state = Database(engine).status()
        finally:
            engine.dispose()
        if state is not DatabaseStatus.OK:
            raise BackupError(f"It was restored, but this version cannot use it: {state}")
        return rows
    finally:
        with _administrator(server) as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


def prune(folder: Path, days: int, now: datetime | None = None) -> list[Path]:
    """Deletes our own backups that are older. Always keeps the newest one."""
    oldest = (now or datetime.now(UTC)) - timedelta(days=days)
    ours = sorted(path for path in folder.iterdir() if FILE_NAME.fullmatch(path.name))
    deleted = []
    for path in ours[:-1]:
        match = FILE_NAME.fullmatch(path.name)
        assert match is not None
        if datetime.strptime(match[1], TIME).replace(tzinfo=UTC) < oldest:
            path.unlink()
            deleted.append(path)
    return deleted


def count_rows(address: URL) -> dict[str, int]:
    engine = _engine(address)
    try:
        with engine.connect() as connection:
            count = "SELECT count(*) FROM "
            return {
                name: connection.scalar(text(f'{count}"{name}"')) or 0
                for name in Base.metadata.tables
            }
    finally:
        engine.dispose()


def _engine(address: URL) -> Engine:
    return create_engine(address, poolclass=NullPool, connect_args={"connect_timeout": 5})


@contextmanager
def _administrator(server: URL) -> Iterator:
    """The database `postgres`, which every server has. Databases are created from there."""
    engine = _engine(server.set(database="postgres"))
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            yield connection
    finally:
        engine.dispose()


def _run(tool: str, server: URL, *arguments: str) -> None:
    """The password goes through the environment. Other users could read it in the arguments."""
    connection = {
        "PGHOST": server.host,
        "PGPORT": str(server.port or 5432),
        "PGUSER": server.username,
        "PGPASSWORD": server.password,
        "PGCONNECT_TIMEOUT": "5",
        "PGSSLMODE": server.query.get("sslmode"),
    }
    known = {name: str(value) for name, value in connection.items() if value}
    done = subprocess.run(
        [_find(tool), "--no-password", *arguments], env=os.environ | known, capture_output=True
    )
    if done.returncode:  # The messages of the tool can contain a row, so they are not repeated.
        raise BackupError(f"{tool} failed with code {done.returncode}")


def _find(tool: str) -> str:
    home = get_settings().pg_home
    if home and (found := shutil.which(tool, path=home / "pgsql" / "bin")):
        return found
    if found := shutil.which(tool):
        return found
    raise BackupError(f"{tool} was not found. Set PG_HOME or add it to PATH")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Back up the saved cases, and test the backup.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "prune"):
        command = commands.add_parser(name)
        command.add_argument("--folder", type=Path, required=True)
        if name == "prune":
            command.add_argument("--days", type=int, required=True)
    for name in ("verify", "restore"):
        command = commands.add_parser(name)
        command.add_argument("file", type=Path)
        if name == "restore":
            command.add_argument("--into", required=True)
    chosen = parser.parse_args(arguments)
    address = get_settings().database_url
    try:
        if chosen.command == "prune":
            print(f"Deleted {len(prune(chosen.folder, chosen.days))} old backups")
            return 0
        if address is None:
            raise BackupError("DATABASE_URL is not set")
        server = make_url(address.get_secret_value())
        match chosen.command:
            case "create":
                print(f"Created {create(server, chosen.folder)}")
            case "verify":
                rows = verify(server, chosen.file)
                print(f"Can be restored: {rows['recovery_sessions']} cases, {rows['plans']} plans")
            case "restore":
                restore(server, chosen.file, chosen.into)
                print(f"Restored into the new database {chosen.into}")
    except BackupError as error:
        print(f"Not done: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # The text of a database error can contain data.
        print(f"Not done: {type(error).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
