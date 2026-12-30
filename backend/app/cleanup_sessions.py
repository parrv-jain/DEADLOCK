"""Delete saved cases whose time is over: python -m app.cleanup_sessions [--dry-run]

Run it once a day, with a scheduler or with CLEANUP_EVERY_HOURS=24. An expired case cannot be opened
in any case. This removes it from the database, and copies of rules that no plan needs any more.
It touches nothing else. Runs may overlap: each row is deleted by one of them.
"""

import argparse
import asyncio
import logging
import sys
from datetime import timedelta

from app.db.models import OwnerRow, SessionRow
from app.db.repository import count_expired, delete_expired, delete_unused_catalogues
from app.db.session import Database, DatabaseError, get_database

logger = logging.getLogger("deadlock.cleanup")
BATCH = 500  # Small, so that each transaction is short.
CATALOGUES_KEPT_FOR = timedelta(days=1)
SECONDS_AFTER_A_FAILURE = 900


def clean(database: Database) -> tuple[int, int, int]:
    """How many cases, browsers and copies of rules were deleted."""

    def delete_all(row: type[SessionRow] | type[OwnerRow]) -> int:
        total = 0
        while True:
            with database.transaction() as db:
                deleted = delete_expired(db, row, BATCH)
            total += deleted
            if deleted < BATCH:
                return total

    # Cases first. A browser never expires before its cases do, and would take them along uncounted.
    cases, browsers = delete_all(SessionRow), delete_all(OwnerRow)
    with database.transaction() as db:
        return cases, browsers, delete_unused_catalogues(db, CATALOGUES_KEPT_FOR)


async def clean_regularly(database: Database, hours: int) -> None:
    """Inside the server, for hosting without a scheduler. A failure never disturbs a request."""
    while True:
        pause = hours * 3600
        try:
            deleted = await asyncio.to_thread(clean, database)
            logger.info("deleted cases=%d browsers=%d rule_copies=%d", *deleted)
        except DatabaseError as error:  # Its text names only the kind of error.
            logger.error("not done: %s", error)
            pause = min(pause, SECONDS_AFTER_A_FAILURE)
        await asyncio.sleep(pause)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Delete saved cases whose time is over.")
    parser.add_argument("--dry-run", action="store_true", help="only count them")
    dry_run = parser.parse_args(arguments).dry_run
    database = get_database()
    try:
        if dry_run:
            with database.transaction() as db:
                cases, browsers = count_expired(db)
            print(f"Expired: {cases} cases, {browsers} browser keys")
        else:
            cases, browsers, copies = clean(database)
            print(f"Deleted: {cases} cases, {browsers} browser keys, {copies} unused rule copies")
    except DatabaseError as error:
        print(f"Not done: {error}", file=sys.stderr)
        return 1
    finally:
        database.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
