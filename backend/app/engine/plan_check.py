"""Checks a finished plan against the rules, without trusting the optimiser or the scheduler.

It walks through the plan day by day. A plan with any problem must not be shown.
"""

from datetime import date

from app.engine.case import DATASET_OF_MODE, Case, Mode
from app.engine.eligibility import why_excluded
from app.engine.plan_results import Plan, PlanStep
from app.engine.reachability import requirements_met
from app.engine.schedule import is_needed
from app.rules.models import Rule, RuleSet, RuleStatus, effective_status


def check_plan(
    plan: Plan, rule_set: RuleSet, case: Case, *, mode: Mode, today: date, max_age_days: int
) -> list[str]:
    """Every problem found, or an empty list for a valid plan."""
    problems = []
    if rule_set.dataset is not DATASET_OF_MODE[mode]:
        problems.append(f"{mode} mode cannot use the {rule_set.dataset} dataset")
    unknown = [step.route for step in plan.steps if step.route not in rule_set.rules]
    if unknown:
        return [*problems, *(f"{rule_id}: no such route" for rule_id in unknown)]

    rules = {step.route: rule_set.rules[step.route] for step in plan.steps}
    if len(rules) < len(plan.steps):
        problems.append("a route is used more than once")
    produced = [rule.obtains for rule in rules.values()]
    if len(set(produced)) < len(produced):
        problems.append("two routes obtain the same item")

    # When each item becomes available, counting only what the rules say.
    ready_on = dict.fromkeys(case.available_at_start, 0)
    for step in sorted(plan.steps, key=lambda step: step.start_day):
        rule = rules[step.route]
        is_verified = effective_status(rule, today, max_age_days) is RuleStatus.VERIFIED
        if exclusion := why_excluded(rule, case, is_verified):
            problems.append(f"{rule.id}: may not be used ({exclusion})")
        if rule.obtains in case.available_at_start:
            problems.append(f"{rule.id}: {rule.obtains} is already held")
        available = {item for item, day in ready_on.items() if day <= step.start_day}
        if step.start_day < 0 or not requirements_met(rule, available):
            problems.append(f"{rule.id}: starts before its requirements are available")
        problems += _check_step(step, rule, available)
        if rule.duration is not None:
            finish = step.start_day + rule.duration.days
            ready_on[rule.obtains] = min(finish, ready_on.get(rule.obtains, finish))

    for goal in sorted(case.goals - ready_on.keys()):
        if plan.is_complete or goal in plan.goals:
            problems.append(f"goal {goal} is not reached")
    if problems:
        return problems

    problems += _check_totals(plan, list(rules.values()))
    goals = case.goals & ready_on.keys()
    for rule_id in rules:
        if not is_needed(rule_id, rules, case.available_at_start, goals):
            problems.append(f"{rule_id}: is not needed")
    return problems


def _check_step(step: PlanStep, rule: Rule, available: set[str]) -> list[str]:
    problems = []
    if rule.fee is None or rule.duration is None or rule.visits is None:
        return [f"{rule.id}: its fee, duration or visits are unknown"]
    shown = (step.obtains, step.duration_days, step.fee_paise, step.visits)
    if shown != (rule.obtains, rule.duration.days, rule.fee.paise, rule.visits.count):
        problems.append(f"{rule.id}: its details differ from the rule")
    if (step.is_immediate, step.fee_lowest_paise) != (
        rule.duration.immediate,
        rule.fee.lowest_paise,
    ):
        problems.append(f"{rule.id}: its labels differ from the rule")
    if step.finish_day != step.start_day + step.duration_days:
        problems.append(f"{rule.id}: its dates do not match its duration")

    handed_over = [set(use.items) for use in step.uses]
    fits = len(handed_over) == len(rule.requires) and all(
        items <= set(group.items) and len(items) >= group.at_least
        for items, group in zip(handed_over, rule.requires, strict=False)
    )
    if not fits or not set().union(*handed_over) <= available:
        problems.append(f"{rule.id}: the listed items do not meet its requirements")
    if rule.one_item_per_group and sum(map(len, handed_over)) > len(set().union(*handed_over)):
        problems.append(f"{rule.id}: one item is listed for two requirements")
    return problems


def _check_totals(plan: Plan, rules: list[Rule]) -> list[str]:
    expected = {
        "elapsed days": (
            plan.totals.elapsed_days,
            max((step.finish_day for step in plan.steps), default=0),
        ),
        "cost": (plan.totals.cost_paise, sum(rule.fee.paise for rule in rules)),
        "visits": (plan.totals.visits, sum(rule.visits.count for rule in rules)),
        "processing days": (plan.processing_days, sum(rule.duration.days for rule in rules)),
    }
    return [
        f"total {name} is {shown}, but the actions add up to {actual}"
        for name, (shown, actual) in expected.items()
        if shown != actual
    ]
