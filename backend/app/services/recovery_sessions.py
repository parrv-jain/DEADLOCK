"""Recovery sessions that are kept in the database: case, plans, events, history.

Internal for now. No HTTP route uses this, because the API has no way yet to pass an access key
safely (see app/db/README.md). The stateless endpoints do not depend on it.

Every write follows the same pattern: read in one short transaction, plan without any connection,
then save everything in a second transaction, if nothing has changed in between.
"""

from dataclasses import dataclass
from uuid import UUID

from app.config import get_settings
from app.db.records import (
    CaseRevision,
    NewSession,
    SavedEvent,
    SavedPlan,
    SessionHistory,
    SessionInfo,
)
from app.db.repository import OpenSession, create_session, open_session
from app.db.session import Database
from app.engine.plan_results import Outcome
from app.rules.models import verified_rules
from app.rules.snapshot import copy_rules, is_same_rule
from app.schemas.case import CaseState, PlanRequest, Preferences, ReplanEvent, ReplanRequest
from app.schemas.responses import PlanResponse
from app.services.catalogue import LoadedRules, RuleCatalogue
from app.services.errors import FieldProblem, InvalidCase, UnknownScenario
from app.services.planning import check_case, plan_with_rules, replan_from

UNFINISHED = {Outcome.TIME_LIMIT, Outcome.FAILED}


class SessionChanged(Exception):
    """Somebody else saved something first. Load the session again."""


class PlanOutdated(Exception):
    """There is no plan for the current case and the current rules. Make one first."""


class PlanNotFound(Exception):
    pass


class UnverifiedPlan(Exception):
    """A plan uses a route that is not verified. It must never be saved."""


@dataclass(frozen=True)
class PlanCheck:
    """A saved plan was right for the rules of its day. This says whether it still is."""

    is_current: bool  # Same case, same rules, same verifications. Only then follow the plan.
    changed_routes: tuple[str, ...]  # Used in the plan, but the rule reads differently now.
    unusable_routes: tuple[str, ...]  # Used in the plan, but gone or no longer verified.


@dataclass(frozen=True)
class CheckedPlan:
    plan: SavedPlan
    check: PlanCheck


@dataclass(frozen=True)
class CurrentSession:
    session: SessionInfo
    revision: CaseRevision
    plan: CheckedPlan | None  # The newest one.


class RecoverySessions:
    def __init__(self, database: Database, catalogue: RuleCatalogue) -> None:
        self._database = database
        self._catalogue = catalogue

    def create(self, case: CaseState, preferences: Preferences) -> NewSession:
        """`case` must be confirmed by the user. The returned access key is shown only once."""
        check_case(case, self._rules(case))
        with self._database.transaction() as db:
            _, created = create_session(db, case, preferences)
        return created

    def load(self, session_id: UUID, access_key: str) -> CurrentSession:
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            revision, plan = opened.current_revision(), opened.plan()
            checked = self._checked(opened, plan, revision) if plan else None
            return CurrentSession(opened.info(), revision, checked)

    def update_case(
        self,
        session_id: UUID,
        access_key: str,
        case: CaseState,
        preferences: Preferences,
        *,
        based_on: int,
    ) -> CaseRevision:
        """Adds a revision. `based_on` is the number of the one that the user edited."""
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            info, edited = opened.info(), opened.current_revision()
        if (case.mode, case.scenario_id) != (info.mode, info.scenario_id):
            message = "a session keeps its rules; start a new session for others"
            raise InvalidCase([FieldProblem("case.mode", message)])
        if case.history != edited.case.history:
            message = "finished work changes only through events"
            raise InvalidCase([FieldProblem("case.history", message)])
        check_case(case, self._rules(case))
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key, for_update=True)
            _expect_revision(opened, based_on)
            return opened.add_revision(case, preferences)

    def make_plan(self, session_id: UUID, access_key: str) -> SavedPlan:
        """Plans the current case. Returns the newest plan if it still holds."""
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            revision, newest = opened.current_revision(), opened.plan()
            if newest and self._checked(opened, newest, revision).check.is_current:
                if newest.response.result.outcome not in UNFINISHED:
                    return newest
        rules = self._rules(revision.case)
        request = PlanRequest(case=revision.case, preferences=revision.preferences)
        response = plan_with_rules(request, rules)
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key, for_update=True)
            _expect_revision(opened, revision.number)
            _expect_version(opened, newest)
            return _save_plan(opened, response, revision, rules)

    def plan(self, session_id: UUID, access_key: str, version: int) -> CheckedPlan:
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            plan = opened.plan(version)
            if plan is None:
                raise PlanNotFound(f"There is no version {version}")
            return self._checked(opened, plan, opened.current_revision())

    def record_event(
        self, session_id: UUID, access_key: str, event: ReplanEvent, *, based_on: int
    ) -> tuple[SavedEvent, SavedPlan]:
        """Applies one event and plans again. The earlier case and plan stay in the history.

        `based_on` is the version that the user was looking at, so sending an event twice fails
        the second time.
        """
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            revision, before = opened.current_revision(), opened.plan()
            if before is None:
                raise PlanOutdated("There is no plan yet")
            if before.version != based_on:
                raise SessionChanged(f"The newest plan is version {before.version}")
            # Otherwise the comparison would mix the event with changes that have other causes.
            if not self._checked(opened, before, revision).check.is_current:
                raise PlanOutdated("The case or the rules have changed since the newest plan")
        rules = self._rules(revision.case)
        request = ReplanRequest(case=revision.case, preferences=revision.preferences, event=event)
        response = replan_from(request, before.response.result, rules)
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key, for_update=True)
            _expect_revision(opened, revision.number)
            _expect_version(opened, before)
            changed = opened.add_revision(response.case, response.preferences)
            after = _save_plan(opened, response, changed, rules)
            saved = opened.add_event(event, response.changes, before.version, after.version)
            return saved, after

    def history(self, session_id: UUID, access_key: str) -> SessionHistory:
        with self._database.transaction() as db:
            return open_session(db, session_id, access_key).history()

    def delete(self, session_id: UUID, access_key: str) -> None:
        with self._database.transaction() as db:
            open_session(db, session_id, access_key, for_update=True).delete()

    # Details

    def _rules(self, case: CaseState) -> LoadedRules:
        return self._catalogue.load(case.mode, case.scenario_id)

    def _checked(self, opened: OpenSession, plan: SavedPlan, current: CaseRevision) -> CheckedPlan:
        response, basis = plan.response, plan.basis
        used = _routes(response)
        try:
            rules = self._rules(response.case)
        except UnknownScenario:  # The demonstration was removed. Its history stays readable.
            return CheckedPlan(plan, PlanCheck(False, (), used))
        rule_set, max_age_days = rules.rule_set, get_settings().rule_max_age_days
        usable = verified_rules(rule_set, rules.today, max_age_days).keys()
        same_rules = copy_rules(rule_set).hash == basis.catalogue_hash
        usable_then = verified_rules(rule_set, basis.as_of, basis.max_age_days).keys()
        changed: tuple[str, ...] = ()
        if not same_rules:
            old = opened.used_rules(plan)
            changed = tuple(
                route
                for route in used
                if not is_same_rule(old.get(route), rule_set.rules.get(route))
            )
        return CheckedPlan(
            plan,
            PlanCheck(
                is_current=same_rules
                and usable == usable_then
                and plan.case_revision == current.number,
                changed_routes=changed,
                unusable_routes=tuple(route for route in used if route not in usable),
            ),
        )


def _routes(response: PlanResponse) -> tuple[str, ...]:
    """Every route in the recommended plan and its alternatives."""
    result = response.result
    plans = [plan for plan in (result.plan, *result.alternatives) if plan is not None]
    return tuple(sorted({step.route for plan in plans for step in plan.steps}))


def _save_plan(
    opened: OpenSession, response: PlanResponse, revision: CaseRevision, rules: LoadedRules
) -> SavedPlan:
    max_age_days = get_settings().rule_max_age_days
    allowed = verified_rules(rules.rule_set, response.result.as_of, max_age_days)
    # The engine already guarantees this. Checked again, because a saved plan stays.
    if unverified := [route for route in _routes(response) if route not in allowed]:
        raise UnverifiedPlan(f"Not verified: {', '.join(unverified)}")
    return opened.add_plan(response, revision.number, copy_rules(rules.rule_set), max_age_days)


def _expect_revision(opened: OpenSession, number: int) -> None:
    current = opened.newest_revision()
    if current != number:
        raise SessionChanged(f"The case is at revision {current}")


def _expect_version(opened: OpenSession, plan: SavedPlan | None) -> None:
    if opened.newest_version() != (plan.version if plan else 0):
        raise SessionChanged("Another plan was saved in the meantime")
