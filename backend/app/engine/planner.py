"""Turns a case into recovery plans: analyse, optimise, schedule, check, explain."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from itertools import groupby

from app.engine.analysis import analyse
from app.engine.case import Case, CaseError, Mode
from app.engine.explain import Explainer
from app.engine.objectives import (
    PRIORITIES,
    SINGLE_OBJECTIVES,
    BalanceScale,
    Objective,
    Weights,
)
from app.engine.optimizer import SolverReport, SolverStatus, select_routes
from app.engine.plan_check import check_plan
from app.engine.plan_results import (
    Bucket,
    Outcome,
    Plan,
    PlanResult,
    PlanStep,
    Stage,
    Use,
)
from app.engine.results import Analysis, GoalStatus, RouteStatus
from app.engine.schedule import build_schedule, items_used, totals, without_unneeded
from app.rules.models import Rule, RuleSet, effective_status

MAX_PLANS = 3
ASSUMPTIONS = (
    "Applications that do not depend on each other run at the same time.",
    "Each application starts on the day everything it needs is available.",
    "Durations are calendar days. Where an official source says that a result comes at once, it "
    "counts as the same day. That does not mean within seconds.",
    "Every application counts its own visits. Visits to the same office are not combined.",
    "Costs are official fees only, without travel, copies or taxes charged on top.",
    "Where a fee varies, the plan counts the highest one.",
    "Offices make the final decision. A plan is based on verified requirements, not a promise.",
)


@dataclass(frozen=True)
class PlanOptions:
    # Shared by all solver runs. If it is reached, results can differ between runs.
    time_limit_seconds: float = 10.0
    weights: Weights = field(default_factory=Weights)


def make_plan(
    rule_set: RuleSet,
    case: Case,
    objective: Objective,
    *,
    mode: Mode,
    today: date,
    max_age_days: int,
    options: PlanOptions | None = None,
) -> PlanResult:
    """Raises CaseError if the case is invalid or has no goals."""
    analysis = analyse(rule_set, case, mode=mode, today=today, max_age_days=max_age_days)
    if not analysis.goals:
        raise CaseError(["goals: choose at least one goal"])
    planner = _Planner(rule_set, case, analysis, max_age_days, options or PlanOptions())
    return planner.result(objective)


class _Planner:
    def __init__(
        self,
        rule_set: RuleSet,
        case: Case,
        analysis: Analysis,
        max_age_days: int,
        options: PlanOptions,
    ) -> None:
        self.rule_set = rule_set
        self.case = case
        self.analysis = analysis
        self.max_age_days = max_age_days
        self.options = options
        self.explain = Explainer(rule_set.items, rule_set.rules)
        self.held = case.available_at_start
        by_status: dict[GoalStatus, list[str]] = {status: [] for status in GoalStatus}
        for goal in analysis.goals:
            by_status[goal.status].append(goal.item)
        self.goals_held = tuple(by_status[GoalStatus.HELD])
        self.goals_blocked = tuple(by_status[GoalStatus.BLOCKED])
        self.targets = tuple(by_status[GoalStatus.ACHIEVABLE])
        # Phase 2 already removed routes that are excluded, blocked, or need their own result.
        self.candidates = {
            route.id: rule_set.rules[route.id]
            for route in analysis.routes
            if route.status in (RouteStatus.READY, RouteStatus.LATER)
        }
        self.reports: dict[Objective, SolverReport] = {}
        self.scale: BalanceScale | None = None
        self.problems: list[str] = []

    def result(self, objective: Objective) -> PlanResult:
        if not self.targets:
            blocked = bool(self.goals_blocked)
            return self._result(objective, Outcome.BLOCKED if blocked else Outcome.NOTHING_TO_DO)
        _require_known_values(self.candidates)

        plans = self._solve_all(objective)
        main = plans.get(objective)
        if main is None:
            return self._result(objective, Outcome.FAILED if self.problems else Outcome.TIME_LIMIT)

        distinct: list[Plan] = []
        for plan in (main, *(plans[key] for key in Objective if key in plans)):
            if all(plan.totals != other.totals for other in distinct):
                distinct.append(plan)
        labelled = [
            replace(plan, best_for=self._best_for(plan, plans)) for plan in distinct[:MAX_PLANS]
        ]
        alternatives = tuple(
            replace(plan, trade_off=self.explain.trade_off(plan.totals, main.totals))
            for plan in labelled[1:]
        )
        outcome = Outcome.PARTIAL if self.goals_blocked else Outcome.COMPLETE
        return self._result(objective, outcome, labelled[0], alternatives)

    # Solving

    def _solve_all(self, objective: Objective) -> dict[Objective, Plan]:
        """The three single-measure plans are always needed, as alternatives and as a scale."""
        wanted = [*SINGLE_OBJECTIVES]
        if objective is Objective.BALANCED:
            wanted.append(objective)
        time_limit = self.options.time_limit_seconds / len(wanted)
        plans: dict[Objective, Plan] = {}
        for current in wanted:
            if current is Objective.BALANCED:
                if len(plans) < len(SINGLE_OBJECTIVES):
                    break  # Without all three there is nothing to balance against.
                self.scale = BalanceScale.from_plans(
                    [plan.totals for plan in plans.values()],
                    self.options.weights,
                    all(r.status is SolverStatus.OPTIMAL for r in self.reports.values()),
                )
            selection = select_routes(
                self.candidates.values(),
                self.held,
                self.targets,
                current,
                time_limit_seconds=time_limit,
                scale=self.scale,
            )
            self.reports[current] = selection.report
            if selection.route_ids is None:
                status = selection.report.status
                if status is not SolverStatus.UNKNOWN:
                    # These goals are known to be reachable, so this is our error, not a dead end.
                    self.problems.append(f"{current}: the solver answered '{status}'")
                continue
            plan = self._plan(current, selection.route_ids, selection.report)
            if plan is not None:
                plans[current] = plan
        return plans

    def _best_for(self, plan: Plan, plans: Mapping[Objective, Plan]) -> tuple[Objective, ...]:
        """Equal totals mean equally good, so a plan can be the best in several ways."""

        def is_best(objective: Objective, best: Plan) -> bool:
            if best.solver.status is not SolverStatus.OPTIMAL:
                return False
            if objective is Objective.BALANCED:
                return self.scale.score(plan.totals) == self.scale.score(best.totals)
            measure = PRIORITIES[objective][0]
            return getattr(plan.totals, measure) == getattr(best.totals, measure)

        return tuple(key for key in Objective if key in plans and is_best(key, plans[key]))

    # Building and checking

    def _plan(
        self, objective: Objective, route_ids: frozenset[str], report: SolverReport
    ) -> Plan | None:
        """None if the plan does not pass every check. The reasons are kept in `problems`."""
        chosen = {rule_id: self.candidates[rule_id] for rule_id in route_ids}
        chosen = without_unneeded(chosen, self.held, self.targets)
        schedule = build_schedule(chosen.values(), self.held)
        if schedule is None:
            self.problems.append(f"{objective}: the chosen routes wait for each other")
            return None

        order = sorted(
            chosen.values(),
            key=lambda rule: (schedule.starts[rule.id], schedule.ready[rule.obtains], rule.id),
        )
        made_by = {rule.obtains: rule.id for rule in order}
        steps = []
        for number, rule in enumerate(order, start=1):
            start, order_in_day = schedule.starts[rule.id]
            used = items_used(rule, schedule)
            waited_for = sorted({item for items in used for item in items} - self.held)
            steps.append(
                PlanStep(
                    number=number,
                    route=rule.id,
                    title=rule.title,
                    office=rule.office,
                    obtains=rule.obtains,
                    bucket=Bucket.DO_NEXT if waited_for else Bucket.DO_NOW,
                    start_day=start,
                    order_in_day=order_in_day,
                    finish_day=start + rule.duration.days,
                    duration_days=rule.duration.days,
                    duration_basis=rule.duration.basis,
                    is_immediate=rule.duration.immediate,
                    fee_paise=rule.fee.paise,
                    fee_lowest_paise=rule.fee.lowest_paise,
                    fee_basis=rule.fee.basis,
                    visits=rule.visits.count,
                    visits_basis=rule.visits.basis,
                    uses=tuple(
                        Use(group.purpose, items)
                        for group, items in zip(rule.requires, used, strict=True)
                    ),
                    after=tuple(made_by[item] for item in waited_for),
                    is_goal=rule.obtains in self.targets,
                    instructions=rule.instructions,
                    limitations=rule.limitations,
                    sources=rule.sources,
                    rule_status=effective_status(rule, self.analysis.as_of, self.max_age_days),
                    explanation=self.explain.step(rule, start, waited_for),
                )
            )
        plan_totals = totals(order, schedule)
        plan = Plan(
            objective=objective,
            best_for=(),
            is_complete=not self.goals_blocked,
            goals=self.targets,
            steps=tuple(steps),
            stages=tuple(
                Stage(day, order, tuple(step.route for step in group))
                for (day, order), group in groupby(
                    steps, key=lambda step: (step.start_day, step.order_in_day)
                )
            ),
            totals=plan_totals,
            processing_days=sum(step.duration_days for step in steps),
            estimated=_estimated(order),
            solver=report,
            summary=self.explain.plan(plan_totals, len(steps), self.targets),
            trade_off=None,
        )
        problems = check_plan(
            plan,
            self.rule_set,
            self.case,
            mode=self.analysis.mode,
            today=self.analysis.as_of,
            max_age_days=self.max_age_days,
        )
        self.problems += [f"{objective}: {problem}" for problem in problems]
        return None if problems else plan

    def _result(
        self,
        objective: Objective,
        outcome: Outcome,
        plan: Plan | None = None,
        alternatives: tuple[Plan, ...] = (),
    ) -> PlanResult:
        notices = list(self.analysis.notices)
        if plan is not None and plan.solver.status is not SolverStatus.OPTIMAL:
            notices.append("Time ran out. This plan is valid, but a better one may exist.")
        if plan is not None and any(
            report.status is SolverStatus.UNKNOWN for report in self.reports.values()
        ):
            notices.append("Time ran out before every alternative was calculated.")
        return PlanResult(
            outcome=outcome,
            headline=self.explain.headline(outcome, self.targets, self.goals_blocked),
            objective=objective,
            mode=self.analysis.mode,
            dataset=self.analysis.dataset,
            as_of=self.analysis.as_of,
            held=self.analysis.held,
            goals=tuple(goal.item for goal in self.analysis.goals),
            goals_already_held=self.goals_held,
            goals_blocked=self.goals_blocked,
            plan=plan,
            alternatives=alternatives,
            solver_runs=tuple(self.reports.items()),
            balance=self.scale,
            assumptions=ASSUMPTIONS if plan is not None else (),
            notices=tuple(notices),
            problems=tuple(self.problems),
            analysis=self.analysis,
        )


def _require_known_values(rules: Mapping[str, Rule]) -> None:
    """Verified rules always have these values. An unknown one must never count as zero."""
    unknown = [
        rule_id
        for rule_id, rule in rules.items()
        if rule.fee is None or rule.duration is None or rule.visits is None
    ]
    if unknown:
        raise ValueError(f"fee, duration or visits unknown for: {', '.join(unknown)}")


def _estimated(rules: list[Rule]) -> tuple[str, ...]:
    bases = {
        "elapsed_days": [rule.duration.basis for rule in rules],
        # A range counts its highest fee, so the total may be too high.
        "cost_paise": [
            rule.fee.basis if rule.fee.lowest_paise is None else "estimate" for rule in rules
        ],
        "visits": [rule.visits.basis for rule in rules],
    }
    return tuple(name for name, values in bases.items() if "estimate" in values)
