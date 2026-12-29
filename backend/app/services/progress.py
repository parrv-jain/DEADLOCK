"""Applications under way: from dates and reports to what the engine needs to know.

Expected days are forecasts. When they are over, the application is overdue and its remaining time
becomes unknown. Nothing here ever turns an application into a recovered document.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from app.engine.case import Case, Ongoing
from app.engine.eligibility import Exclusion
from app.engine.plan_results import PlanResult
from app.engine.results import Analysis
from app.rules.models import Rule, RuleSet
from app.schemas.case import ApplicationInProgress, CaseState, ReplanEvent, TimeLeft
from app.schemas.responses import ProgressSummary
from app.services.errors import FieldProblem

INDIA = timezone(timedelta(hours=5, minutes=30))  # Dates are those of the offices.


def current_day() -> date:
    return datetime.now(INDIA).date()


@dataclass(frozen=True)
class Forecast:
    basis: TimeLeft
    days_left: int | None  # None: unknown.
    expected_on: date | None  # Kept when it has passed, so that the person sees what was expected.

    @property
    def is_overdue(self) -> bool:
        return self.expected_on is not None and self.days_left is None


def forecast(application: ApplicationInProgress, rule: Rule, day: date) -> Forecast:
    match application.time_left:
        case TimeLeft.UNKNOWN:
            return Forecast(TimeLeft.UNKNOWN, None, None)
        case TimeLeft.REPORTED:
            expected = application.reported_on + timedelta(days=application.days_left)
        case TimeLeft.FROM_RULE:
            if rule.duration is None:
                return Forecast(TimeLeft.UNKNOWN, None, None)
            expected = application.started_on + timedelta(days=rule.duration.days)
    left = (expected - day).days
    return Forecast(application.time_left, left if left >= 0 else None, expected)


def engine_case(case: CaseState, rule_set: RuleSet, day: date) -> Case:
    """`case` must have passed `progress_problems`."""
    in_progress = tuple(
        Ongoing(
            route=entry.route,
            days_left=forecast(entry, rule_set.rules[entry.route], day).days_left,
            fee_paid=entry.fee_paid,
            visits_done=entry.visits_done,
        )
        for entry in case.in_progress
    )
    return Case(
        held=frozenset(case.held),
        goals=frozenset(case.goals),
        facts=dict(case.facts),
        jurisdiction=case.jurisdiction,
        unavailable_rules=frozenset(case.refused_routes),
        in_progress=in_progress,
    )


def progress_problems(case: CaseState, rule_set: RuleSet, day: date) -> Iterable[FieldProblem]:
    for index, entry in enumerate(case.in_progress):
        field = f"case.in_progress[{index}]"
        if entry.route not in rule_set.rules:
            yield FieldProblem(f"{field}.route", f"unknown route {entry.route}")
        if entry.reported_on > day:
            yield FieldProblem(f"{field}.reported_on", "is in the future")
        if entry.started_on > entry.reported_on:
            yield FieldProblem(f"{field}.started_on", "is after the day of the report")


def summaries(
    case: CaseState, result: PlanResult, rule_set: RuleSet, day: date
) -> list[ProgressSummary]:
    relied_on = {step.route for step in result.plan.steps} if result.plan else set()
    return [
        _summary(entry, rule_set, day, entry.route in relied_on, result.analysis)
        for entry in case.in_progress
    ]


def _summary(
    entry: ApplicationInProgress, rule_set: RuleSet, day: date, relied_on: bool, analysis: Analysis
) -> ProgressSummary:
    rule = rule_set.rules[entry.route]
    expected = forecast(entry, rule, day)
    return ProgressSummary(
        route=rule.id,
        title=rule.title,
        office=rule.office,
        obtains=rule.obtains,
        started_on=entry.started_on,
        reported_on=entry.reported_on,
        days_so_far=(day - entry.started_on).days,
        time_left=expected.basis,
        days_left=expected.days_left,
        expected_on=expected.expected_on,
        is_overdue=expected.is_overdue,
        usual_days=rule.duration.days if rule.duration else None,
        usual_days_basis=rule.duration.basis if rule.duration else None,
        fee_paid=entry.fee_paid,
        paid_paise=spent(entry, rule),
        fee_left_paise=0 if entry.fee_paid else (rule.fee.paise if rule.fee else None),
        visits_done=entry.visits_done,
        visits_left=max(0, rule.visits.count - entry.visits_done) if rule.visits else None,
        relied_on=relied_on,
        note=None if relied_on else _why_not_relied_on(rule, analysis),
    )


def spent(entry: ApplicationInProgress, rule: Rule) -> int | None:
    """What was paid so far. None if it was paid but the amount is not certain."""
    if not entry.fee_paid:
        return 0
    if entry.paid_paise is not None:
        return entry.paid_paise
    return rule.fee.paise if rule.fee and rule.fee.lowest_paise is None else None


def _why_not_relied_on(rule: Rule, analysis: Analysis) -> str:
    if rule.obtains in analysis.held:
        return "You already have this document. Stop following the application if it is settled."
    route = next(route for route in analysis.routes if route.id == rule.id)
    match route.excluded_because:
        case None:
            return (
                "Your plan does not need this application. It keeps running: nothing was "
                "withdrawn, and a fee may still be due."
            )
        case Exclusion.UNSUPPORTED_APPLICATION:
            return (
                "Something that this application requires is not marked as available, so your plan "
                "does not rely on it. Check your answers."
            )
        case Exclusion.UNVERIFIED:
            return "The rule behind it is not verified any more, so your plan does not rely on it."
        case _:
            return (
                "By your answers, this way does not apply to you or is not certain to, so your "
                "plan does not rely on it. Ask the office."
            )


def report_from(event: ReplanEvent, day: date) -> ApplicationInProgress:
    """The state that `application_started` and `progress_updated` describe."""
    return ApplicationInProgress(**event.model_dump(exclude={"type"}), reported_on=day)
