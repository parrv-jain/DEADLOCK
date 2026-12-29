"""Shapes stored sessions for the API. Decides nothing."""

from collections.abc import Iterable
from uuid import UUID

from app.config import get_settings
from app.db.records import PlanSummary, SavedEvent, SessionSummary
from app.engine.compare import PlanChanges
from app.schemas.case import CaseState, ReplanEvent
from app.schemas.responses import PreviousPlan
from app.schemas.sessions import (
    CaseStatus,
    GoalProgress,
    GoalState,
    HistoricalPlan,
    HistoryEntry,
    PlanCause,
    PlanComparison,
    RecordedEvent,
    SavedCase,
    SavedCaseList,
    SavedCaseSummary,
    SavedHistory,
    SavedPlanCheck,
    SavedPlanInfo,
)
from app.services.catalogue import RuleCatalogue
from app.services.checklist import make_checklist
from app.services.errors import UnknownScenario
from app.services.recovery_sessions import (
    UNFINISHED,
    CheckedPlan,
    CheckedSummary,
    CurrentSession,
    RecoverySessions,
)

HASH_CHARACTERS_SHOWN = 12


def describe_case(current: CurrentSession, catalogue: RuleCatalogue) -> SavedCase:
    session, revision = current.session, current.revision
    return SavedCase(
        id=session.id,
        mode=session.mode,
        scenario_id=session.scenario_id,
        scenario_title=_scenario_title(session.scenario_id, catalogue),
        incident=session.incident,
        created_at=session.created_at,
        updated_at=session.updated_at,
        expires_at=session.expires_at,
        revision=revision.number,
        case=revision.case,
        preferences=revision.preferences,
        plan=_newest_plan(current.plan, catalogue) if current.plan else None,
    )


def describe_event(
    event: SavedEvent, before: CheckedPlan, current: CurrentSession, catalogue: RuleCatalogue
) -> RecordedEvent:
    return RecordedEvent(
        saved=describe_case(current, catalogue),
        event=event.event,
        previous=_previous(before),
        changes=event.changes,
    )


def describe_list(entries: Iterable[CheckedSummary], catalogue: RuleCatalogue) -> SavedCaseList:
    settings = get_settings()
    return SavedCaseList(
        retention_days=settings.session_retention_days,
        most_cases=settings.sessions_per_browser,
        cases=[_summary(entry.summary, entry.is_current, catalogue) for entry in entries],
    )


def describe_history(
    sessions: RecoverySessions, session_id: UUID, access_key: str, catalogue: RuleCatalogue
) -> SavedHistory:
    history = sessions.history(session_id, access_key)
    events = {event.resulting_version: event for event in history.events}
    entries: list[HistoryEntry] = []
    before: PlanSummary | None = None
    for plan in history.plans:
        event = events.get(plan.version)
        changes = event.changes if event else None
        if before is not None and event is None:
            changes = sessions.compare(session_id, access_key, before.version, plan.version)
        recommended = plan.options[0] if plan.options else None
        entries.append(
            HistoryEntry(
                version=plan.version,
                created_at=plan.created_at,
                cause=_cause(plan, before, event),
                event=event.event if event else None,
                outcome=plan.outcome,
                headline=plan.headline,
                totals=recommended.totals if recommended else None,
                days_are_minimum=bool(plan.open_ended),
                steps=len(recommended.actions) if recommended else 0,
                goals_planned=list(plan.goals_planned),
                goals_blocked=list(plan.goals_blocked),
                changes=changes,
                as_of=plan.basis.as_of,
                rules_version=_rules_version(plan.basis.catalogue_hash),
                rules_changed=before is not None
                and before.basis.catalogue_hash != plan.basis.catalogue_hash,
                is_newest=plan is history.plans[-1],
            )
        )
        before = plan
    used = {name for entry in entries for name in _ids(entry)}
    names = _names(history.revisions[-1].case, catalogue)
    return SavedHistory(
        entries=entries[::-1], names={key: names[key] for key in sorted(used & names.keys())}
    )


def describe_old_plan(
    sessions: RecoverySessions, session_id: UUID, access_key: str, version: int
) -> HistoricalPlan:
    chosen = sessions.plan(session_id, access_key, version)
    newest = sessions.history(session_id, access_key).plans[-1].version
    comparison = None
    if version != newest:
        changes = sessions.compare(session_id, access_key, version, newest)
        comparison = PlanComparison(previous=_previous(chosen), changes=changes)
    return HistoricalPlan(
        plan=_plan_info(chosen), is_newest=version == newest, comparison=comparison
    )


# Details


def _newest_plan(checked: CheckedPlan, catalogue: RuleCatalogue) -> SavedPlanInfo:
    """Adds the checklist to a plan from before there was one, if its rules are still the same."""
    info, response = _plan_info(checked), checked.plan.response
    if response.checklist is None and checked.check.is_current:
        rules = catalogue.load(response.case.mode, response.case.scenario_id)
        checklist = make_checklist(response.case, response.result, rules)
        info.response = response.model_copy(update={"checklist": checklist})
    return info


def _plan_info(checked: CheckedPlan) -> SavedPlanInfo:
    plan, check = checked.plan, checked.check
    return SavedPlanInfo(
        version=plan.version,
        created_at=plan.created_at,
        rules_version=_rules_version(plan.basis.catalogue_hash),
        response=plan.response,
        check=SavedPlanCheck(
            is_current=check.is_current,
            case_changed=check.case_changed,
            rules_changed=check.rules_changed,
            verifications_changed=check.verifications_changed,
            changed_routes=check.changed_routes,
            unusable_routes=check.unusable_routes,
        ),
    )


def _previous(checked: CheckedPlan) -> PreviousPlan:
    result = checked.plan.response.result
    return PreviousPlan(outcome=result.outcome, headline=result.headline, plan=result.plan)


def _summary(entry: SessionSummary, is_current: bool, catalogue: RuleCatalogue) -> SavedCaseSummary:
    session, case, plan = entry.session, entry.revision.case, entry.plan
    usable = plan if is_current and plan and plan.outcome not in UNFINISHED else None
    recommended = usable.options[0] if usable and usable.options else None
    names = _names(case, catalogue)

    def state(goal: str) -> GoalState:
        if goal in case.held:
            return GoalState.RECOVERED
        if usable is None:
            return GoalState.OPEN
        return GoalState.ON_HOLD if goal in usable.goals_blocked else GoalState.PLANNED

    goals = [
        GoalProgress(item=goal, name=names.get(goal, goal), state=state(goal))
        for goal in case.goals
    ]
    return SavedCaseSummary(
        id=session.id,
        mode=session.mode,
        scenario_title=_scenario_title(session.scenario_id, catalogue),
        incident=session.incident,
        created_at=session.created_at,
        updated_at=session.updated_at,
        expires_at=session.expires_at,
        status=_status({goal.state for goal in goals}),
        goals=goals,
        applications_done=len(case.history),
        applications_in_progress=len(case.in_progress),
        steps_left=len(recommended.actions) if recommended else (0 if usable else None),
        days_left=recommended.totals.elapsed_days if recommended else None,
        days_are_minimum=bool(usable and usable.open_ended),
    )


def _status(states: set[GoalState]) -> CaseStatus:
    if GoalState.OPEN in states:
        return CaseStatus.NEEDS_PLAN
    if GoalState.ON_HOLD in states:
        within_reach = states - {GoalState.ON_HOLD}
        return CaseStatus.PARTLY_ON_HOLD if within_reach else CaseStatus.ON_HOLD
    return CaseStatus.UNDER_WAY if GoalState.PLANNED in states else CaseStatus.RECOVERED


def _cause(plan: PlanSummary, before: PlanSummary | None, event: SavedEvent | None) -> PlanCause:
    if before is None:
        return PlanCause.FIRST
    if event is not None:
        return PlanCause.EVENT
    if plan.case_revision != before.case_revision:
        return PlanCause.CASE_EDITED
    return PlanCause.PLANNED_AGAIN


def _rules_version(catalogue_hash: str) -> str:
    return catalogue_hash[:HASH_CHARACTERS_SHOWN]


def _scenario_title(scenario_id: str | None, catalogue: RuleCatalogue) -> str | None:
    if scenario_id is None:
        return None
    try:
        return catalogue.scenario(scenario_id).title
    except UnknownScenario:  # The demonstration was removed. What was saved stays readable.
        return None


def _names(case: CaseState, catalogue: RuleCatalogue) -> dict[str, str]:
    """As the current rules call things. An ID that they do not know any more has no name."""
    try:
        rule_set = catalogue.load(case.mode, case.scenario_id).rule_set
    except UnknownScenario:
        return {}
    items = {item.id: item.name for item in rule_set.items.values()}
    return items | {rule.id: rule.title for rule in rule_set.rules.values()}


def _ids(entry: HistoryEntry) -> set[str]:
    ids = {*entry.goals_planned, *entry.goals_blocked}
    if entry.event:
        ids |= _event_ids(entry.event)
    if entry.changes:
        ids |= _changed_goals(entry.changes)
    return ids


def _event_ids(event: ReplanEvent) -> set[str]:
    named = {getattr(event, name, None) for name in ("route", "item", "fact")}
    return {*getattr(event, "goals", ()), *(value for value in named if value)}


def _changed_goals(changes: PlanChanges) -> set[str]:
    return {
        *changes.goals_reached,
        *changes.goals_unlocked,
        *changes.goals_blocked,
        *changes.goals_added,
        *changes.goals_dropped,
    }
