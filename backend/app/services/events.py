"""Applies one replanning event to a case. Confirmed facts and finished work are kept."""

from typing import Any

from app.rules.models import ItemKind, RuleSet
from app.schemas.case import (
    ApplicationResult,
    CaseState,
    FactCorrected,
    GoalsChanged,
    ItemFound,
    ItemRecovered,
    PastApplication,
    Preferences,
    PreferencesChanged,
    ReplanEvent,
    RouteRefused,
)
from app.services.errors import FieldProblem, InvalidCase


def apply_event(
    case: CaseState, preferences: Preferences, event: ReplanEvent, rule_set: RuleSet
) -> tuple[CaseState, Preferences]:
    match event:
        case RouteRefused():
            _check_route(event.route, rule_set)
            if event.route in case.refused_routes:
                raise _problem("route", f"{event.route} is already marked as refused")
            entry = _past(event, ApplicationResult.REFUSED)
            return (
                _changed(
                    case,
                    refused_routes=[*case.refused_routes, event.route],
                    history=[*case.history, entry],
                ),
                preferences,
            )
        case ItemRecovered():
            _check_new_item(event.item, case, rule_set)
            history = case.history
            if event.route is not None:
                _check_route(event.route, rule_set)
                if rule_set.rules[event.route].obtains != event.item:
                    raise _problem("route", f"{event.route} does not lead to {event.item}")
                if event.route in case.refused_routes:
                    raise _problem("route", f"{event.route} was refused")
                history = [*history, _past(event, ApplicationResult.RECOVERED)]
            return _changed(case, held=[*case.held, event.item], history=history), preferences
        case ItemFound():
            _check_new_item(event.item, case, rule_set)
            return _changed(case, held=[*case.held, event.item]), preferences
        case FactCorrected():
            facts = {fact: value for fact, value in case.facts.items() if fact != event.fact}
            item = rule_set.items.get(event.fact)
            if item is None or item.kind is not ItemKind.FACT:
                raise _problem("fact", f"{event.fact} is not a known question")
            if event.value is not None:
                facts[event.fact] = event.value
            return _changed(case, facts=facts), preferences
        case GoalsChanged():
            return _changed(case, goals=event.goals), preferences
        case PreferencesChanged():
            return case, event.preferences


def _changed(case: CaseState, **changes: Any) -> CaseState:
    """Validated again, unlike model_copy."""
    return CaseState.model_validate(case.model_dump() | changes)


def _past(event: RouteRefused | ItemRecovered, result: ApplicationResult) -> PastApplication:
    return PastApplication(
        route=event.route,
        result=result,
        paid_paise=event.paid_paise,
        visits=event.visits,
        days=event.days,
    )


def _check_route(route: str, rule_set: RuleSet) -> None:
    if route not in rule_set.rules:
        raise _problem("route", f"unknown route {route}")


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
