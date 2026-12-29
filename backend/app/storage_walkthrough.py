"""Save, replan and delete one fictional session in the database: python -m app.storage_walkthrough

Uses DATABASE_URL. It creates its own session and deletes only that one, also after an error.
"""

import sys

from app.db.records import SavedPlan
from app.db.repository import OwnerNotFound
from app.db.session import DatabaseError, DatabaseStatus, get_database
from app.engine.explain import rupees
from app.schemas.case import RouteRefused
from app.services.catalogue import get_catalogue
from app.services.recovery_sessions import RecoverySessions

SCENARIO, REFUSED = "flood", "birth_record_express"


def show(title: str, plan: SavedPlan) -> None:
    result = plan.response.result
    print(f"{title}: version {plan.version}, {result.outcome}")
    if result.plan:
        totals = result.plan.totals
        print(f"  {totals.elapsed_days} days, {rupees(totals.cost_paise)}")
    print(f"  Rules {plan.basis.catalogue_hash[:12]}, judged on {plan.basis.as_of}")


def main() -> int:
    database = get_database()
    status = database.status()
    print(f"Database: {status}")
    if status is DatabaseStatus.NEEDS_MIGRATION:
        print("Run: python -m alembic upgrade head", file=sys.stderr)
    if status is not DatabaseStatus.OK:
        return 1
    try:
        _run(RecoverySessions(database, get_catalogue()))
    except DatabaseError as error:
        print(f"Not saved: {error}", file=sys.stderr)
        return 1
    finally:
        database.close()
    return 0


def _run(sessions: RecoverySessions) -> None:
    scenario = get_catalogue().scenario(SCENARIO)
    print(f"Fictional case: {scenario.title}")
    created = sessions.create(scenario.case(), scenario.preferences())
    owner = (created.session.id, created.access_key)
    try:
        first = sessions.make_plan(*owner)
        show("Saved plan", first)
        event = RouteRefused(type="route_refused", route=REFUSED)
        saved, second = sessions.record_event(*owner, event, based_on=first.version)
        show("After the refusal", second)
        for notification in saved.changes.notifications:
            print(f"  {notification.text}")
        unchanged = sessions.plan(*owner, first.version).plan.response == first.response
        print(f"First plan still stored unchanged: {unchanged}")
        history = sessions.history(*owner)
        print(
            f"History: {len(history.revisions)} cases, {len(history.plans)} plans, "
            f"{len(history.events)} event"
        )
    finally:
        sessions.delete(*owner)
    try:
        sessions.load(*owner)
    except OwnerNotFound:
        print("Session and access key deleted")


if __name__ == "__main__":
    sys.exit(main())
