"""Is this configuration fit for the internet? python -m app.check_production

Run it where the server runs, with its settings. It changes nothing and prints no secret. Each line
is one of these:

    ok        verified here
    MUST FIX  unsafe or broken. The command then ends with an error
    advice    works, but could be better
    confirm   cannot be seen from here, so a person has to look. Never a sign that it was done
"""

import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

from app.api.sessions import cookie_name
from app.config import Settings, get_settings
from app.db.session import Database, DatabaseError, DatabaseStatus, get_database
from app.engine.case import Mode
from app.rules.loader import RuleLoadError
from app.services.catalogue import RuleCatalogue, get_catalogue
from app.services.information import count_rules


class Kind(StrEnum):
    OK = "ok"
    MUST = "MUST FIX"
    ADVICE = "advice"
    CONFIRM = "confirm"


@dataclass(frozen=True)
class Finding:
    kind: Kind
    text: str

    @property
    def must(self) -> bool:
        return self.kind is Kind.MUST


# What no program inside the server can see. See docs/DEPLOYMENT.md.
FOR_A_PERSON = (
    "HTTPS works at the public address, and its certificate is renewed by itself.",
    "Only ports 80 and 443 can be reached from outside. Not 3000, 5432 or 8000.",
    "Exactly TRUSTED_PROXY_HOPS proxies add an address to X-Forwarded-For.",
    "One process of the backend runs, without an access log. Its limits count in memory.",
    "Backups are made daily, encrypted, copied elsewhere, and were restored once on trial.",
    "Backups and logs are deleted in time, also at the second place.",
    "The disk with the database is encrypted, and few people can sign in to the server.",
    "A person is told when /health/ready fails.",
    "The website says who runs it, and that it shows fictional demonstrations.",
)
LIMITS = (
    "reads_per_minute", "plans_per_minute", "changes_per_hour",
    "ai_requests_per_minute", "ai_requests_per_client_minute", "ai_requests_per_client_day",
)  # fmt: skip
PAGES_WAIT_SECONDS = 60  # PLAN_TIMEOUT_MS of the website.


def _judge(good: bool, verified: str, otherwise: str, kind: Kind = Kind.MUST) -> Finding:
    return Finding(Kind.OK, verified) if good else Finding(kind, otherwise)


def check_settings(settings: Settings) -> Iterator[Finding]:
    yield _judge(
        not settings.uses_local_site,
        "The API pages for developers are hidden.",
        "CORS_ORIGINS lists only this computer. Set the address of the website.",
    )
    yield _judge(
        all(origin.startswith("https://") for origin in settings.cors_origins),
        "Only https:// addresses are allowed as the website.",
        "Every address in CORS_ORIGINS must start with https://.",
    )
    if len(settings.cors_origins) > 1:
        yield Finding(Kind.ADVICE, "CORS_ORIGINS lists several websites. One is enough.")
    if not settings.uses_local_site:
        assert cookie_name(settings).startswith("__Host-")
        yield Finding(Kind.OK, "The cookie of saved cases is Secure, and only for this host.")
    yield _judge(
        not settings.ai_real_cases,
        "Real people cannot be described to the AI service.",
        "AI_REAL_CASES is on. Real people must not be described yet.",
    )
    yield _judge(
        settings.trusted_proxy_hops > 0 or settings.api_proxy_secret is not None,
        "Limits use the address that the website reports. Nobody else is answered."
        if settings.api_proxy_secret
        else f"Limits use the address from {settings.trusted_proxy_hops} own proxy or proxies.",
        "TRUSTED_PROXY_HOPS is 0. Behind a proxy, all visitors then share one limit.",
    )
    yield _judge(
        settings.cleanup_every_hours > 0,
        f"Expired cases are deleted every {settings.cleanup_every_hours} hours.",
        "CLEANUP_EVERY_HOURS is 0. Run `python -m app.cleanup_sessions` daily instead.",
        Kind.ADVICE,
    )
    yield _judge(
        settings.max_concurrent_plans <= (os.cpu_count() or 1),
        "There is a processor for each plan that may be made at the same time.",
        "MAX_CONCURRENT_PLANS is above the number of processors.",
        Kind.ADVICE,
    )
    yield _judge(
        # Replanning makes two sets of plans, after waiting for a place.
        2 * settings.solver_time_limit_seconds + 5 <= PAGES_WAIT_SECONDS,
        "The solver ends before the pages stop waiting.",
        "SOLVER_TIME_LIMIT_SECONDS is so high that pages stop waiting before an answer.",
        Kind.ADVICE,
    )
    defaults = Settings.model_fields
    loose = [name for name in LIMITS if getattr(settings, name) > 10 * defaults[name].default]
    yield _judge(
        not loose,
        "Limits for visitors are at most ten times the tested ones.",
        f"Far above the tested limits: {', '.join(loose).upper()}.",
        Kind.ADVICE,
    )
    if settings.database_url is None:
        yield Finding(Kind.ADVICE, "There is no DATABASE_URL, so nobody can save a case.")


def check_rules(catalogue: RuleCatalogue) -> Iterator[Finding]:
    try:
        official = catalogue.load(Mode.VERIFIED, None)
        demonstrations = len(catalogue.scenarios())
    except (RuleLoadError, OSError) as error:
        yield Finding(Kind.MUST, f"The rules cannot be read: {type(error).__name__}.")
        return
    yield _judge(
        demonstrations > 0,
        f"{demonstrations} demonstrations can be loaded.",
        "There are no demonstrations. The folder tests/fixtures/rules is missing.",
    )
    verified = count_rules(official).verified
    yield Finding(Kind.OK, f"Real rules can be read. Verified by a person: {verified}.")


def check_database(settings: Settings, database: Database) -> Iterator[Finding]:
    state = database.status()
    if state is DatabaseStatus.NEEDS_MIGRATION:
        message = "The tables do not belong to this version. Migrate them as the owner"
        yield Finding(Kind.MUST, f"{message}: python -m alembic upgrade head.")
        return
    if state is not DatabaseStatus.OK:
        yield Finding(Kind.MUST, f"The database is not ready: {state}.")
        return
    yield Finding(Kind.OK, "The database answers, and its tables belong to this version.")
    try:
        with database.transaction() as db:
            yield from _check_role(db)
            yield from _check_logging(settings, db)
            yield from _check_connection(settings, db)
    except DatabaseError as error:
        yield Finding(Kind.MUST, f"The database could not be examined: {error}.")


def _check_role(db: Session) -> Iterator[Finding]:
    role = db.execute(
        text(
            "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls,"
            " EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public' AND"
            " pg_has_role(tableowner, 'MEMBER')),"
            " has_table_privilege('plans', 'UPDATE') FROM pg_roles WHERE rolname = current_user"
        )
    ).one()
    yield _judge(
        not role[0],
        "The server's database role is no administrator.",
        "The server's database role is an administrator.",
    )
    yield _judge(
        not (role[1] or role[2]),
        "The role can change neither tables nor old plans.",
        "The server's database role can change tables or old plans. See ops/database_roles.sql.",
    )


def _check_logging(settings: Settings, db: Session) -> Iterator[Finding]:
    if _host(settings).endswith(".neon.tech"):
        message = "Neon decides what its PostgreSQL logs. A refused row could appear there"
        yield Finding(Kind.CONFIRM, f"{message}: see docs/FREE_DEPLOYMENT.md.")
        return

    def setting(name: str) -> str | None:
        return db.scalar(text("SELECT current_setting(:name, true)"), {"name": name})

    yield _judge(
        setting("log_error_verbosity") == "terse",
        "PostgreSQL does not log refused rows.",
        "PostgreSQL logs refused rows. Set log_error_verbosity to terse.",
    )
    yield _judge(
        setting("log_parameter_max_length_on_error") == "0",
        "PostgreSQL does not log values after an error.",
        "PostgreSQL logs values. Set log_parameter_max_length_on_error to 0.",
    )
    if setting("log_statement") in ("mod", "all") or setting("log_min_duration_statement") != "-1":
        if setting("log_parameter_max_length") != "0":
            message = "PostgreSQL logs statements with their values"
            yield Finding(Kind.MUST, f"{message}. Set log_parameter_max_length to 0.")


def _host(settings: Settings) -> str:
    assert settings.database_url is not None
    return make_url(settings.database_url.get_secret_value()).host or ""


def _check_connection(settings: Settings, db: Session) -> Iterator[Finding]:
    host = _host(settings)
    if host in ("localhost", "127.0.0.1", "::1", ""):
        return
    # Asks this end. Behind a proxy like Neon's, the database itself sees no encryption.
    driver = db.connection().connection.driver_connection
    if driver is not None and driver.pgconn.ssl_in_use:
        yield Finding(Kind.OK, "The connection to the database is encrypted.")
    elif "." in host or ":" in host:
        message = "The connection to the database is not encrypted. Use sslmode"
        yield Finding(Kind.MUST, f"{message}.")
    else:  # A name without a dot exists only inside a network, like that of containers.
        message = f"The connection to `{host}` is not encrypted, so it must not leave this computer"
        yield Finding(Kind.CONFIRM, f"{message}.")


def main() -> int:
    settings, database = get_settings(), get_database()
    findings = [*check_settings(settings), *check_rules(get_catalogue())]
    if settings.database_url is not None:
        findings += check_database(settings, database)
    database.close()
    findings += (Finding(Kind.CONFIRM, text) for text in FOR_A_PERSON)
    for kind in Kind:
        for finding in findings:
            if finding.kind is kind:
                print(f"{kind:<8}  {finding.text}")
    count = {kind: sum(finding.kind is kind for finding in findings) for kind in Kind}
    print(
        f"{count[Kind.OK]} verified, {count[Kind.MUST]} to fix, {count[Kind.ADVICE]} for "
        f"information, {count[Kind.CONFIRM]} for a person to confirm: see docs/DEPLOYMENT.md."
    )
    return 1 if count[Kind.MUST] else 0


if __name__ == "__main__":
    sys.exit(main())
