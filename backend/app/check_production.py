"""Is this configuration fit for the internet? python -m app.check_production

Reads the settings and asks the database. Changes nothing and prints no secret. It cannot see what
is in front of the server: the certificate, the proxy and the firewall have to be checked there.
"""

import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass

from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.session import Database, DatabaseError, DatabaseStatus, get_database


@dataclass(frozen=True)
class Finding:
    must: bool  # False: advice.
    text: str


def check_settings(settings: Settings) -> Iterator[Finding]:
    if settings.uses_local_site:
        yield Finding(
            True, "CORS_ORIGINS lists only this computer. Set the address of the website."
        )
    if any(not origin.startswith("https://") for origin in settings.cors_origins):
        yield Finding(True, "Every address in CORS_ORIGINS must start with https://.")
    if settings.ai_real_cases:
        yield Finding(True, "AI_REAL_CASES is on. Real people must not be described yet.")
    if settings.trusted_proxy_hops == 0:
        text = "TRUSTED_PROXY_HOPS is 0. Behind a proxy, all visitors then share one limit."
        yield Finding(True, text)
    if settings.cleanup_every_hours == 0:
        text = "CLEANUP_EVERY_HOURS is 0. Run `python -m app.cleanup_sessions` daily instead."
        yield Finding(False, text)
    if settings.max_concurrent_plans > (os.cpu_count() or 1):
        yield Finding(False, "MAX_CONCURRENT_PLANS is above the number of processors.")
    if settings.database_url is None:
        yield Finding(False, "There is no DATABASE_URL, so nobody can save a case.")


def check_database(settings: Settings, database: Database) -> Iterator[Finding]:
    state = database.status()
    if state is not DatabaseStatus.OK:
        yield Finding(True, f"The database is not ready: {state}.")
        return
    try:
        with database.transaction() as db:
            yield from _check_role(db)
            yield from _check_logging(db)
            yield from _check_connection(settings, db)
    except DatabaseError as error:
        yield Finding(True, f"The database could not be examined: {error}.")


def _check_role(db: Session) -> Iterator[Finding]:
    role = db.execute(
        text(
            "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls,"
            " EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public' AND"
            " pg_has_role(tableowner, 'MEMBER')),"
            " has_table_privilege('plans', 'UPDATE') FROM pg_roles WHERE rolname = current_user"
        )
    ).one()
    if role[0]:
        yield Finding(True, "The server's database role is an administrator.")
    if role[1] or role[2]:
        message = "The server's database role can change tables or old plans"
        yield Finding(True, f"{message}. See ops/database_roles.sql.")


def _check_logging(db: Session) -> Iterator[Finding]:
    def setting(name: str) -> str | None:
        return db.scalar(text("SELECT current_setting(:name, true)"), {"name": name})

    if setting("log_error_verbosity") != "terse":
        yield Finding(True, "PostgreSQL logs refused rows. Set log_error_verbosity to terse.")
    if setting("log_parameter_max_length_on_error") != "0":
        yield Finding(True, "PostgreSQL logs values. Set log_parameter_max_length_on_error to 0.")
    if setting("log_statement") in ("mod", "all") or setting("log_min_duration_statement") != "-1":
        if setting("log_parameter_max_length") != "0":
            message = "PostgreSQL logs statements with their values"
            yield Finding(True, f"{message}. Set log_parameter_max_length to 0.")


def _check_connection(settings: Settings, db: Session) -> Iterator[Finding]:
    assert settings.database_url is not None
    host = make_url(settings.database_url.get_secret_value()).host
    if host in ("localhost", "127.0.0.1", "::1", None):
        return
    encrypted = db.scalar(text("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()"))
    if not encrypted:
        yield Finding(True, "The connection to the database is not encrypted. Use sslmode.")


def main() -> int:
    settings, database = get_settings(), get_database()
    findings = list(check_settings(settings))
    if settings.database_url is not None:
        findings += check_database(settings, database)
    database.close()
    for finding in findings:
        print(f"{'MUST FIX' if finding.must else 'advice  '}  {finding.text}")
    must = sum(finding.must for finding in findings)
    print(f"{must} to fix, {len(findings) - must} for information.")
    print("Not checked here: HTTPS, proxy, firewall, backups. See docs/DEPLOYMENT.md.")
    return 1 if must else 0


if __name__ == "__main__":
    sys.exit(main())
