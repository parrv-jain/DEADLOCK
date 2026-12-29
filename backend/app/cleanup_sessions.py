"""Delete saved cases whose time is over: python -m app.cleanup_sessions [--dry-run]

Run it once a day, for example with the Windows Task Scheduler or cron. An expired case cannot be
opened in any case. This removes it from the database. It touches nothing that has not expired.
"""

import argparse
import sys

from app.db.models import OwnerRow, SessionRow
from app.db.repository import count_expired, delete_expired
from app.db.session import Database, DatabaseError, get_database

BATCH = 500  # Small, so that each transaction is short.


def clean(database: Database) -> tuple[int, int]:
    """How many cases and browsers were deleted."""

    def delete_all(row: type[SessionRow] | type[OwnerRow]) -> int:
        total = 0
        while True:
            with database.transaction() as db:
                deleted = delete_expired(db, row, BATCH)
            total += deleted
            if deleted < BATCH:
                return total

    # Cases first. A browser never expires before its cases do, and would take them along uncounted.
    return delete_all(SessionRow), delete_all(OwnerRow)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Delete saved cases whose time is over.")
    parser.add_argument("--dry-run", action="store_true", help="only count them")
    dry_run = parser.parse_args(arguments).dry_run
    database = get_database()
    try:
        if dry_run:
            with database.transaction() as db:
                cases, browsers = count_expired(db)
        else:
            cases, browsers = clean(database)
    except DatabaseError as error:
        print(f"Not done: {error}", file=sys.stderr)
        return 1
    finally:
        database.close()
    print(f"{'Expired' if dry_run else 'Deleted'}: {cases} cases, {browsers} browser keys")
    return 0


if __name__ == "__main__":
    sys.exit(main())
