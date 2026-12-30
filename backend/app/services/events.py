"""Applies one replanning event to a case. Confirmed facts and finished work are kept.

What can happen to an application:

    not started --started--> in progress --updated--> in progress
    not started or in progress --recovered--> finished, and the document is held
    not started or in progress --refused--> closed for this person
    in progress --stopped--> not started, with what it cost in the history

Everything else is refused here, whatever the page offered.
"""

from datetime import date
from typing import Any

from app.config import get_settings
from app.engine.progress import why_not_startable
from app.rules.models import ItemKind, Rule, RuleSet, RuleStatus, effective_status
from app.schemas.case import (
    ApplicationInProgress,
    ApplicationResult,
    ApplicationStarted,
    ApplicationStopped,
    CaseState,
    FactCorrected,
    GoalsChanged,
    ItemFound,
    ItemRecovered,
    PastApplication,
    Preferences,
    PreferencesChanged,
    ProgressUpdated,
    ReplanEvent,
    RouteRefused,
)
from app.services import progress
from app.services.catalogue import LoadedRules
from app.services.errors import FieldProblem, InvalidCase


def apply_event(
    case: CaseState, preferences: Preferences, event: ReplanEvent, rules: LoadedRules, day: date
) -> tuple[CaseState, Preferences]:
    """`day` is the calendar day of the event. Dates in the case are compared with it."""
    if isinstance(event, PreferencesChanged):
        return case, event.preferences
    return _changed(case, **_changes(case, event, rules, day)), preferences


def _changes(case: CaseState, event: ReplanEvent, rules: LoadedRules, day: date) -> dict[str, Any]:
    rule_set = rules.rule_set
    match event:
        case ApplicationStarted():
            rule = _rule(event.route, rule_set)
            status = effective_status(rule, rules.today, get_settings().rule_max_age_days)
            reason = why_not_startable(
                rule,
                progress.engine_case(case, rule_set, day),
                rule_set,
                is_verified=status is RuleStatus.VERIFIED,
            )
            if reason:
                raise _problem("route", reason)
            return {"in_progress": [*case.in_progress, _report(event, day)]}
        case ProgressUpdated():
            _running(event.route, case)
            return {
                "in_progress": [
                    _report(event, day) if entry.route == event.route else entry
                    for entry in case.in_progress
                ]
            }
        case ApplicationStopped():
            running = _running(event.route, case)
            changes: dict[str, Any] = {"in_progress": _without(case, event.route)}
            if not event.by_mistake:
                rule = _rule(event.route, rule_set)
                entry = _past(running, rule, ApplicationResult.STOPPED, running, day)
                changes["history"] = [*case.history, entry]
            return changes
        case RouteRefused():
            rule = _rule(event.route, rule_set)
            if event.route in case.refused_routes:
                raise _problem("route", f"{event.route} is already marked as refused")
            running = _find(event.route, case)
            entry = _past(event, rule, ApplicationResult.REFUSED, running, day)
            return {
                "refused_routes": [*case.refused_routes, event.route],
                "history": [*case.history, entry],
                "in_progress": _without(case, event.route),
            }
        case ItemRecovered():
            _check_new_item(event.item, case, rule_set)
            changes = {"held": [*case.held, event.item]}
            if event.route is not None:
                rule = _rule(event.route, rule_set)
                if rule.obtains != event.item:
                    raise _problem("route", f"{event.route} does not lead to {event.item}")
                if event.route in case.refused_routes:
                    raise _problem("route", f"{event.route} was refused")
                running = _find(event.route, case)
                entry = _past(event, rule, ApplicationResult.RECOVERED, running, day)
                changes["history"] = [*case.history, entry]
                changes["in_progress"] = _without(case, event.route)
            return changes
        case ItemFound():
            _check_new_item(event.item, case, rule_set)
            return {"held": [*case.held, event.item]}
        case FactCorrected():
            facts = {fact: value for fact, value in case.facts.items() if fact != event.fact}
            item = rule_set.items.get(event.fact)
            if item is None or item.kind is not ItemKind.FACT:
                raise _problem("fact", f"{event.fact} is not a known question")
            if event.value is not None:
                facts[event.fact] = event.value
            return {"facts": facts}
        case GoalsChanged():
            return {"goals": event.goals}


def _changed(case: CaseState, **changes: Any) -> CaseState:
    """Validated again, unlike model_copy."""
    return CaseState.model_validate(case.model_dump() | changes)


# Applications in progress


def _find(route: str, case: CaseState) -> ApplicationInProgress | None:
    return next((entry for entry in case.in_progress if entry.route == route), None)


def _running(route: str, case: CaseState) -> ApplicationInProgress:
    found = _find(route, case)
    if found is None:
        raise _problem("route", f"{route} is not in progress")
    return found


def _without(case: CaseState, route: str) -> list[ApplicationInProgress]:
    return [entry for entry in case.in_progress if entry.route != route]


def _report(event: ApplicationStarted | ProgressUpdated, day: date) -> ApplicationInProgress:
    if event.started_on > day:
        raise _problem("started_on", "is in the future")
    return progress.report_from(event, day)


def _past(
    event: RouteRefused | ItemRecovered | ApplicationInProgress,
    rule: Rule,
    result: ApplicationResult,
    running: ApplicationInProgress | None,
    day: date,
) -> PastApplication:
    """What was reported now comes first, then what was known while it was in progress."""
    paid = event.paid_paise
    visits = getattr(event, "visits", None)
    days = getattr(event, "days", None)
    if running is not None:
        # An unpaid fee may have been paid at the end, so a success falls back on the rule.
        if paid is None and (running.fee_paid or result is not ApplicationResult.RECOVERED):
            paid = progress.spent(running, rule)
        usual = rule.visits.count if rule.visits else 0
        if visits is None and (
            result is not ApplicationResult.RECOVERED or running.visits_done >= usual
        ):
            visits = running.visits_done
        if days is None:
            days = (day - running.started_on).days
    return PastApplication(route=rule.id, result=result, paid_paise=paid, visits=visits, days=days)


# Checks


def _rule(route: str, rule_set: RuleSet) -> Rule:
    if route not in rule_set.rules:
        raise _problem("route", f"unknown route {route}")
    return rule_set.rules[route]


def _check_new_item(item_id: str, case: CaseState, rule_set: RuleSet) -> None:
    item = rule_set.items.get(item_id)
    if item is None:
        raise _problem("item", f"unknown item {item_id}")
    if item.kind is ItemKind.FACT:
        raise _problem("item", f"{item_id} is a question; use fact_corrected")
    if item_id in case.held:
        raise _problem("item", f"{item_id} is already held")


def _problem(field: str, message: str) -> InvalidCase:
    return InvalidCase([FieldProblem(f"event.{field}", message)])
