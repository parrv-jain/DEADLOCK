"""Connects requests to the engine. No planning decisions are made here."""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from functools import lru_cache
from threading import BoundedSemaphore

from app.config import get_settings
from app.engine.analysis import analyse
from app.engine.case import CaseError
from app.engine.case import check_case as check_engine_case
from app.engine.compare import compare_plans
from app.engine.objectives import Weights
from app.engine.plan_results import Bucket, PlanResult
from app.engine.planner import PlanOptions, make_plan
from app.engine.results import GoalStatus
from app.engine.view import graph_view
from app.schemas.case import (
    AnalyseRequest,
    ApplicationResult,
    CaseState,
    PlanRequest,
    Preferences,
    ReplanRequest,
)
from app.schemas.responses import (
    AnalyseResponse,
    Board,
    HistorySummary,
    OnHoldItem,
    PastApplicationSummary,
    PastValue,
    PlanResponse,
    PreviousPlan,
    ReplanResponse,
    ValueBasis,
)
from app.services import progress
from app.services.catalogue import LoadedRules, RuleCatalogue
from app.services.checklist import make_checklist
from app.services.errors import Busy, FieldProblem, InvalidCase
from app.services.events import apply_event

logger = logging.getLogger("deadlock.plan")
SECONDS_TO_WAIT_FOR_A_SLOT = 5


def check_case(case: CaseState, rules: LoadedRules) -> None:
    """Whether every ID in the case exists in these rules. Raises InvalidCase."""
    day = progress.current_day()
    _check_records(case, rules, day)
    with _readable_errors():
        engine_case = progress.engine_case(case, rules.rule_set, day)
        check_engine_case(engine_case, rules.rule_set, rules.mode)


def analyse_case(request: AnalyseRequest, catalogue: RuleCatalogue) -> AnalyseResponse:
    rules = _load(request.case, catalogue)
    day = progress.current_day()
    _check_records(request.case, rules, day)
    with _readable_errors():
        engine_case = progress.engine_case(request.case, rules.rule_set, day)
        analysis = analyse(rules.rule_set, engine_case, **_context(rules))
    graph = graph_view(rules.rule_set, analysis, whole_dataset=request.whole_graph)
    return AnalyseResponse(case=request.case, analysis=analysis, graph=graph)


def plan_case(
    request: PlanRequest, catalogue: RuleCatalogue, day: date | None = None
) -> PlanResponse:
    return plan_with_rules(request, _load(request.case, catalogue), day)


def plan_with_rules(
    request: PlanRequest, rules: LoadedRules, day: date | None = None
) -> PlanResponse:
    """Day 0 of the plan is `day`, normally today."""
    day = day or progress.current_day()
    with _solver_slot():
        result = _plan(request.case, request.preferences, request.time_limit_seconds, rules, day)
    return PlanResponse(**_plan_parts(request.case, request.preferences, result, rules, day))


def replan_case(
    request: ReplanRequest, catalogue: RuleCatalogue, day: date | None = None
) -> ReplanResponse:
    """The previous plan is worked out again, so a client cannot send a made-up one."""
    rules = _load(request.case, catalogue)
    day = day or progress.current_day()
    with _solver_slot():
        before = _plan(request.case, request.preferences, request.time_limit_seconds, rules, day)
        return _replan(request, before, rules, day)


def replan_from(request: ReplanRequest, before: PlanResult, rules: LoadedRules) -> ReplanResponse:
    """For a previous plan that this server saved itself. Never pass one from a client."""
    with _solver_slot():
        return _replan(request, before, rules, progress.current_day())


def _replan(
    request: ReplanRequest, before: PlanResult, rules: LoadedRules, day: date
) -> ReplanResponse:
    _check_records(request.case, rules, day)
    case, preferences = apply_event(request.case, request.preferences, request.event, rules, day)
    after = _plan(case, preferences, request.time_limit_seconds, rules, day)
    return ReplanResponse(
        **_plan_parts(case, preferences, after, rules, day),
        event=request.event,
        previous=PreviousPlan(outcome=before.outcome, headline=before.headline, plan=before.plan),
        changes=compare_plans(before, after),
    )


# Calling the engine


def _load(case: CaseState, catalogue: RuleCatalogue) -> LoadedRules:
    return catalogue.load(case.mode, case.scenario_id)


def _context(rules: LoadedRules) -> dict:
    max_age_days = get_settings().rule_max_age_days
    return {"mode": rules.mode, "today": rules.today, "max_age_days": max_age_days}


def _plan(
    case: CaseState,
    preferences: Preferences,
    time_limit: float | None,
    rules: LoadedRules,
    day: date,
) -> PlanResult:
    _check_records(case, rules, day)
    most = get_settings().solver_time_limit_seconds
    weights = Weights(**preferences.weights.model_dump())
    options = PlanOptions(time_limit_seconds=min(time_limit or most, most), weights=weights)
    started = time.perf_counter()
    with _readable_errors():
        result = make_plan(
            rules.rule_set,
            progress.engine_case(case, rules.rule_set, day),
            preferences.objective,
            options=options,
            **_context(rules),
        )
    # How the solver did, and nothing about whose documents these are.
    logger.info(
        "outcome=%s solver=%s objective=%s ms=%d",
        result.outcome,
        result.plan.solver.status if result.plan else "-",
        preferences.objective,
        round((time.perf_counter() - started) * 1000),
    )
    return result


@lru_cache
def _slots() -> BoundedSemaphore:
    return BoundedSemaphore(get_settings().max_concurrent_plans)


@contextmanager
def _solver_slot() -> Iterator[None]:
    """Solving is heavy, so only a few requests may do it at once."""
    if not _slots().acquire(timeout=SECONDS_TO_WAIT_FOR_A_SLOT):
        raise Busy("Too many plans are being calculated. Try again in a few seconds.")
    try:
        yield
    finally:
        _slots().release()


@contextmanager
def _readable_errors() -> Iterator[None]:
    """The engine writes problems as `field: message`, with its own field names."""
    fields = {
        "held": "case.held",
        "goals": "case.goals",
        "facts": "case.facts",
        "unavailable_rules": "case.refused_routes",
        "in_progress": "case.in_progress",
    }
    try:
        yield
    except CaseError as error:
        details = []
        for problem in error.problems:
            name, _, message = problem.partition(": ")
            known = name in fields and message
            details.append(FieldProblem(fields[name], message) if known else
                           FieldProblem(None, problem))  # fmt: skip
        raise InvalidCase(details) from None


def _check_records(case: CaseState, rules: LoadedRules, day: date) -> None:
    """Whether finished work and applications in progress agree with the rest of the case."""
    problems = list(progress.progress_problems(case, rules.rule_set, day))
    for index, entry in enumerate(case.history):
        field = f"case.history[{index}].route"
        rule = rules.rule_set.rules.get(entry.route)
        if rule is None:
            problems.append(FieldProblem(field, f"unknown route {entry.route}"))
        elif entry.result is ApplicationResult.RECOVERED and rule.obtains not in case.held:
            message = f"{rule.obtains} was recovered, so it must be in case.held"
            problems.append(FieldProblem(field, message))
        elif entry.result is ApplicationResult.REFUSED and entry.route not in case.refused_routes:
            message = f"{entry.route} was refused, so it must be in case.refused_routes"
            problems.append(FieldProblem(field, message))
    if problems:
        raise InvalidCase(problems)


# Shaping the response


def _plan_parts(
    case: CaseState, preferences: Preferences, result: PlanResult, rules: LoadedRules, day: date
) -> dict:
    return {
        "case": case,
        "preferences": preferences,
        "result": result,
        "board": _board(result),
        "graph": graph_view(rules.rule_set, result.analysis),
        "history": _history(case, rules),
        "progress": progress.summaries(case, result, rules.rule_set, day),
        "checklist": make_checklist(case, result, rules),
        "counted_from": day,
    }


def _board(result: PlanResult) -> Board:
    steps = result.plan.steps if result.plan else ()
    items = {item.id: item for item in result.analysis.items}
    return Board(
        in_progress=[step.route for step in steps if step.bucket is Bucket.IN_PROGRESS],
        do_now=[step.route for step in steps if step.bucket is Bucket.DO_NOW],
        do_next=[step.route for step in steps if step.bucket is Bucket.DO_NEXT],
        on_hold=[
            OnHoldItem(
                item=goal.item,
                name=items[goal.item].name,
                reason=goal.reason,
                explanation=goal.explanation,
                deadlocks=items[goal.item].deadlocks,
                unverified_leads=items[goal.item].unverified_leads,
                unlock_options=goal.unlock_options,
            )
            for goal in result.analysis.goals
            if goal.status is GoalStatus.BLOCKED
        ],
    )


def _history(case: CaseState, rules: LoadedRules) -> HistorySummary:
    applications = []
    for entry in case.history:
        rule = rules.rule_set.rules[entry.route]
        # A refused application may have been stopped halfway, so the rule says nothing about it.
        assume_rule = entry.result is ApplicationResult.RECOVERED
        applications.append(
            PastApplicationSummary(
                route=rule.id,
                title=rule.title,
                obtains=rule.obtains,
                result=entry.result,
                paid_paise=_past_value(
                    entry.paid_paise, rule.fee.paise if rule.fee else None, assume_rule
                ),
                visits=_past_value(
                    entry.visits, rule.visits.count if rule.visits else None, assume_rule
                ),
                days=_past_value(
                    entry.days, rule.duration.days if rule.duration else None, assume_rule
                ),
            )
        )
    values = [value for a in applications for value in (a.paid_paise, a.visits, a.days)]
    return HistorySummary(
        applications=applications,
        paid_paise=sum(a.paid_paise.value or 0 for a in applications),
        visits=sum(a.visits.value or 0 for a in applications),
        processing_days=sum(a.days.value or 0 for a in applications),
        has_unknown_values=any(value.basis is ValueBasis.UNKNOWN for value in values),
        includes_rule_values=any(value.basis is ValueBasis.FROM_RULE for value in values),
    )


def _past_value(reported: int | None, from_rule: int | None, assume_rule: bool) -> PastValue:
    if reported is not None:
        return PastValue(value=reported, basis=ValueBasis.REPORTED)
    if assume_rule and from_rule is not None:
        return PastValue(value=from_rule, basis=ValueBasis.FROM_RULE)
    return PastValue(value=None, basis=ValueBasis.UNKNOWN)
