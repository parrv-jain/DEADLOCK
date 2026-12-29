"""Recovery sessions that are kept in the database: case, plans, events, history.

Each belongs to one browser, which shows its secret access key with every call. `app/api/sessions`
offers them over HTTP. The stateless endpoints do not depend on any of this.

Every write follows the same pattern: read in one short transaction, plan without any connection,
then save everything in a second transaction, if nothing has changed in between.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.records import (
    CaseRevision,
    NewSession,
    RuleBasis,
    SavedEvent,
    SavedPlan,
    SessionHistory,
    SessionInfo,
    SessionSummary,
)
from app.db.repository import (
    OpenSession,
    Owner,
    OwnerNotFound,
    SessionNotFound,
    create_owner,
    find_owner,
    open_session,
)
from app.db.session import Database
from app.engine.compare import PlanChanges, compare_plans
from app.engine.plan_results import Outcome
from app.rules.models import verified_rules
from app.rules.snapshot import copy_rules, is_same_rule
from app.schemas.case import CaseState, PlanRequest, Preferences, ReplanEvent, ReplanRequest
from app.schemas.extraction import IncidentType
from app.schemas.responses import PlanResponse
from app.services.catalogue import LoadedRules, RuleCatalogue
from app.services.errors import FieldProblem, InvalidCase, UnknownScenario
from app.services.planning import check_case, plan_with_rules, replan_from
from app.services.progress import current_day

__all__ = ["OwnerNotFound", "RecoverySessions", "SessionNotFound"]
UNUSED_KEY_KEPT_FOR = timedelta(days=1)
UNFINISHED = {Outcome.TIME_LIMIT, Outcome.FAILED}


class SessionChanged(Exception):
    """Somebody else saved something first. Load the session again."""


class PlanOutdated(Exception):
    """There is no plan for the current case and the current rules. Make one first."""


class PlanNotFound(Exception):
    pass


class TooManySessions(Exception):
    """This browser has saved as many sessions as it may."""


class RequestReused(Exception):
    """A request ID came back with other content, so it is not the same request."""


class UnverifiedPlan(Exception):
    """A plan uses a route that is not verified. It must never be saved."""


@dataclass(frozen=True)
class PlanCheck:
    """A saved plan was right for the rules of its day. This says whether it still is."""

    case_changed: bool = False
    rules_changed: bool = False  # They read differently now, or are gone.
    verifications_changed: bool = False  # The same rules, but others count as verified now.
    changed_routes: tuple[str, ...] = ()  # Used in the plan, but the rule reads differently now.
    unusable_routes: tuple[str, ...] = ()  # Used in the plan, but gone or no longer verified.

    @property
    def is_current(self) -> bool:
        """Only then follow the plan."""
        return not (self.case_changed or self.rules_changed or self.verifications_changed)


@dataclass(frozen=True)
class CheckedPlan:
    plan: SavedPlan
    check: PlanCheck


@dataclass(frozen=True)
class CurrentSession:
    session: SessionInfo
    revision: CaseRevision
    plan: CheckedPlan | None  # The newest one.


@dataclass(frozen=True)
class CheckedSummary:
    summary: SessionSummary
    is_current: bool  # Whether there is a plan that may still be followed.


class RecoverySessions:
    def __init__(self, database: Database, catalogue: RuleCatalogue) -> None:
        self._database = database
        self._catalogue = catalogue

    # Starting

    def create(
        self, case: CaseState, preferences: Preferences, *, access_key: str | None = None
    ) -> NewSession:
        """Without a plan. `case` must be confirmed by the user."""
        check_case(case, self._rules(case))
        with self._database.transaction() as db:
            owner, key = _owner_for(db, access_key)
            opened = owner.create_session(case, preferences, _kept_for())
            return NewSession(opened.info(), key)

    def prepare(self, access_key: str | None) -> str | None:
        """Hands out a key before anything is saved. Returns None if the browser has a valid one.

        If the answer to the first save is lost, the browser then already has the key to what was
        saved, and repeating the request finds it. An unused key opens nothing and expires soon.
        """
        with self._database.transaction() as db:
            if access_key is not None:
                try:
                    find_owner(db, access_key)
                    return None
                except OwnerNotFound:
                    pass
            return create_owner(db, UNUSED_KEY_KEPT_FOR)[1]

    def save(
        self,
        case: CaseState,
        preferences: Preferences,
        *,
        access_key: str | None,
        request_id: UUID,
        incident: IncidentType | None = None,
    ) -> NewSession:
        """A confirmed case together with its first plan, or nothing.

        Returns the key that opens it: the given one if it is valid, otherwise a new one.
        """
        rules = self._rules(case)
        check_case(case, rules)
        response = plan_with_rules(PlanRequest(case=case, preferences=preferences), rules)
        with self._database.transaction() as db:
            owner, key = _owner_for(db, access_key)
            opened = owner.session_of_request(request_id)
            if opened is not None:
                first = opened.revision(1)
                if (first.case, first.preferences) != (case, preferences):
                    raise RequestReused("This request ID was used for another case")
                return NewSession(opened.info(), key)
            if owner.count() >= get_settings().sessions_per_browser:
                raise TooManySessions("This browser cannot save any more sessions")
            opened = owner.create_session(
                case, preferences, _kept_for(), incident=incident, request_id=request_id
            )
            _save_plan(opened, response, opened.current_revision(), rules)
            return NewSession(opened.info(), key)

    # Reading. Opening a session counts as using it.

    def overview(self, access_key: str | None) -> tuple[CheckedSummary, ...]:
        """The sessions of this browser. Without a valid key: OwnerNotFound."""
        with self._database.transaction() as db:
            if access_key is None:
                db.connection()  # Reports a database that is down, instead of "nothing saved".
                raise OwnerNotFound("No access key")
            owner = find_owner(db, access_key)
            _renew(owner)
            summaries = owner.sessions()
        return tuple(
            CheckedSummary(entry, entry.plan is not None and self._still_holds(entry))
            for entry in summaries
        )

    def load(self, session_id: UUID, access_key: str) -> CurrentSession:
        with self._database.transaction() as db:
            owner = find_owner(db, access_key)
            opened = owner.session(session_id)
            _renew(owner, opened)
            revision, plan = opened.current_revision(), opened.plan()
            checked = self._checked(opened, plan, revision) if plan else None
            return CurrentSession(opened.info(), revision, checked)

    def plan(self, session_id: UUID, access_key: str, version: int) -> CheckedPlan:
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            return self._checked(opened, _plan(opened, version), opened.current_revision())

    def compare(self, session_id: UUID, access_key: str, before: int, after: int) -> PlanChanges:
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            old, new = _plan(opened, before), _plan(opened, after)
        return compare_plans(old.response.result, new.response.result)

    def history(self, session_id: UUID, access_key: str) -> SessionHistory:
        with self._database.transaction() as db:
            return open_session(db, session_id, access_key).history()

    # Changing

    def update_case(
        self,
        session_id: UUID,
        access_key: str,
        case: CaseState,
        preferences: Preferences,
        *,
        based_on: int,
        incident: IncidentType | None = None,
    ) -> CaseRevision:
        """Adds a revision. `based_on` is the number of the one that the user edited.

        Saving what is already there changes nothing, so repeating a request is harmless.
        """
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            info, edited = opened.info(), opened.current_revision()
        if (case.mode, case.scenario_id) != (info.mode, info.scenario_id):
            message = "a session keeps its rules; start a new session for others"
            raise InvalidCase([FieldProblem("case.mode", message)])
        check_case(case, self._rules(case))
        with self._database.transaction() as db:
            owner = find_owner(db, access_key, for_update=True)
            opened = owner.session(session_id)
            current = opened.current_revision()
            if (current.case, current.preferences) != (case, preferences):
                _expect_revision(opened, based_on)
                if case.history != edited.case.history:
                    message = "finished work changes only through events"
                    raise InvalidCase([FieldProblem("case.history", message)])
                if case.in_progress != edited.case.in_progress:
                    message = "applications in progress change only through events"
                    raise InvalidCase([FieldProblem("case.in_progress", message)])
                current = opened.add_revision(case, preferences)
            opened.set_incident(incident)
            owner.renew(opened, _kept_for())
            return current

    def make_plan(self, session_id: UUID, access_key: str) -> SavedPlan:
        """Plans the current case. Returns the newest plan if it still holds.

        With an application in progress, a plan holds for one day: afterwards less time is left.
        """
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            revision, newest = opened.current_revision(), opened.plan()
            if newest and self._checked(opened, newest, revision).check.is_current:
                is_of_today = newest.response.counted_from == current_day()
                if newest.response.result.outcome not in UNFINISHED and (
                    is_of_today or not revision.case.in_progress
                ):
                    return newest
        rules = self._rules(revision.case)
        request = PlanRequest(case=revision.case, preferences=revision.preferences)
        response = plan_with_rules(request, rules)
        with self._database.transaction() as db:
            owner = find_owner(db, access_key, for_update=True)
            opened = owner.session(session_id)
            _expect_revision(opened, revision.number)
            _expect_version(opened, newest)
            owner.renew(opened, _kept_for())
            return _save_plan(opened, response, revision, rules)

    def record_event(
        self,
        session_id: UUID,
        access_key: str,
        event: ReplanEvent,
        *,
        based_on: int,
        request_id: UUID | None = None,
    ) -> tuple[SavedEvent, SavedPlan]:
        """Applies one event and plans again. The earlier case and plan stay in the history.

        `based_on` is the version that the user was looking at, so sending an event twice fails
        the second time. With the same `request_id`, the second time returns the first result.
        """
        with self._database.transaction() as db:
            opened = open_session(db, session_id, access_key)
            if done := _already_recorded(opened, event, request_id):
                return done
            revision, before = opened.current_revision(), opened.plan()
            if before is None:
                raise PlanOutdated("There is no plan yet")
            if before.version != based_on:
                # The same request, sent twice, may have been saved since the first look.
                if done := _already_recorded(opened, event, request_id):
                    return done
                raise SessionChanged(f"The newest plan is version {before.version}")
            # Otherwise the comparison would mix the event with changes that have other causes.
            if not self._checked(opened, before, revision).check.is_current:
                raise PlanOutdated("The case or the rules have changed since the newest plan")
        rules = self._rules(revision.case)
        request = ReplanRequest(case=revision.case, preferences=revision.preferences, event=event)
        response = replan_from(request, before.response.result, rules)
        with self._database.transaction() as db:
            owner = find_owner(db, access_key, for_update=True)
            opened = owner.session(session_id)
            if done := _already_recorded(opened, event, request_id):
                return done
            _expect_revision(opened, revision.number)
            _expect_version(opened, before)
            changed = opened.add_revision(response.case, response.preferences)
            after = _save_plan(opened, response, changed, rules)
            saved = opened.add_event(
                event, response.changes, before.version, after.version, request_id
            )
            owner.renew(opened, _kept_for())
            return saved, after

    def delete(self, session_id: UUID, access_key: str) -> bool:
        """Returns whether the key opens nothing any more. It is then gone as well."""
        with self._database.transaction() as db:
            owner = find_owner(db, access_key, for_update=True)
            owner.session(session_id).delete()
            return owner.delete_if_unused()

    # Details

    def _rules(self, case: CaseState) -> LoadedRules:
        return self._catalogue.load(case.mode, case.scenario_id)

    def _checked(self, opened: OpenSession, plan: SavedPlan, current: CaseRevision) -> CheckedPlan:
        case_changed = plan.case_revision != current.number
        return CheckedPlan(
            plan,
            self._check(
                current.case,
                plan.basis,
                case_changed,
                used=_routes(plan.response),
                old_rules=lambda: opened.used_rules(plan),
            ),
        )

    def _still_holds(self, entry: SessionSummary) -> bool:
        assert entry.plan is not None
        case_changed = entry.plan.case_revision != entry.revision.number
        return self._check(entry.revision.case, entry.plan.basis, case_changed).is_current

    def _check(
        self,
        case: CaseState,
        basis: RuleBasis,
        case_changed: bool,
        *,
        used: tuple[str, ...] = (),
        old_rules: Callable[[], Mapping[str, Any]] = dict,
    ) -> PlanCheck:
        try:
            rules = self._rules(case)
        except UnknownScenario:  # The demonstration was removed. Its history stays readable.
            return PlanCheck(case_changed, rules_changed=True, unusable_routes=used)
        rule_set, max_age_days = rules.rule_set, get_settings().rule_max_age_days
        usable = verified_rules(rule_set, rules.today, max_age_days).keys()
        usable_then = verified_rules(rule_set, basis.as_of, basis.max_age_days).keys()
        rules_changed = copy_rules(rule_set).hash != basis.catalogue_hash
        old = old_rules() if rules_changed and used else {}
        return PlanCheck(
            case_changed=case_changed,
            rules_changed=rules_changed,
            verifications_changed=not rules_changed and usable != usable_then,
            changed_routes=tuple(
                route
                for route in used
                if rules_changed and not is_same_rule(old.get(route), rule_set.rules.get(route))
            ),
            unusable_routes=tuple(route for route in used if route not in usable),
        )


def _kept_for() -> timedelta:
    return timedelta(days=get_settings().session_retention_days)


def _owner_for(db: Session, access_key: str | None) -> tuple[Owner, str]:
    if access_key is not None:
        try:
            return find_owner(db, access_key, for_update=True), access_key
        except OwnerNotFound:
            pass  # Never adopt a key that this server did not hand out. Start with a new one.
    return create_owner(db, _kept_for())


def _renew(owner: Owner, opened: OpenSession | None = None) -> None:
    kept_for = _kept_for()
    if (opened or owner).needs_renewal(kept_for):
        owner.renew(opened, kept_for)


def _plan(opened: OpenSession, version: int) -> SavedPlan:
    plan = opened.plan(version)
    if plan is None:
        raise PlanNotFound(f"There is no version {version}")
    return plan


def _already_recorded(
    opened: OpenSession, event: ReplanEvent, request_id: UUID | None
) -> tuple[SavedEvent, SavedPlan] | None:
    done = opened.event_of_request(request_id) if request_id else None
    if done is None:
        return None
    if done.event != event:
        raise RequestReused("This request ID was used for another event")
    return done, _plan(opened, done.resulting_version)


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
