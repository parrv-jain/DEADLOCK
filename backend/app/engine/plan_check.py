"""Checks a finished plan against the rules, without trusting the optimiser or the scheduler.

It does the steps one by one, in the order in which they are listed. A result counts only after the
step that delivers it, so a circle fails at its first step, whatever the days say. The earliest
places are worked out again in a different way than the scheduler does it. A plan with any problem
must not be shown.
"""

from collections.abc import Collection, Iterable
from datetime import date
from itertools import groupby

from app.engine.case import DATASET_OF_MODE, Case, Mode
from app.engine.eligibility import why_excluded
from app.engine.plan_results import Bucket, Plan, PlanStep
from app.engine.reachability import requirements_met
from app.rules.models import Rule, RuleSet, RuleStatus, effective_status

Place = tuple[int, int]  # Day, and order within the day.
FIRST: Place = (0, 1)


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

    problems += _check_order(plan)
    # When each item becomes available, counting only what the rules say.
    held = case.available_at_start
    ready_on = dict.fromkeys(held, 0)
    made_at: dict[str, Place] = {}
    made_by: dict[str, str] = {}
    for step in plan.steps:
        rule = rules[step.route]
        place = _place(step)
        is_verified = effective_status(rule, today, max_age_days) is RuleStatus.VERIFIED
        if exclusion := why_excluded(rule, case, is_verified):
            problems.append(f"{rule.id}: may not be used ({exclusion})")
        if rule.obtains in held:
            problems.append(f"{rule.id}: {rule.obtains} is already held")
        available = {
            item
            for item, day in ready_on.items()
            if day <= step.start_day and (item in held or made_at[item] < place)
        }
        if step.start_day < 0 or not requirements_met(rule, available):
            problems.append(f"{rule.id}: starts before its requirements are available")
        problems += _check_step(step, rule, available)
        problems += _check_waiting(step, rule, held, made_by)
        if rule.duration is not None and rule.obtains not in ready_on:
            ready_on[rule.obtains] = step.start_day + rule.duration.days
            made_at[rule.obtains] = place
            made_by[rule.obtains] = rule.id

    for goal in sorted(case.goals - ready_on.keys()):
        if plan.is_complete or goal in plan.goals:
            problems.append(f"goal {goal} is not reached")
    if problems:
        return problems

    problems += _check_totals(plan, list(rules.values()))
    starts, ready = _earliest(rules.values(), held)
    for step in plan.steps:
        if starts[step.route] < _place(step):
            problems.append(f"{step.route}: could start earlier")
    goals = case.goals & ready_on.keys()
    for rule_id in rules:
        _, without = _earliest((rule for key, rule in rules.items() if key != rule_id), held)
        if goals <= without.keys() and _last_day(without) <= _last_day(ready):
            problems.append(f"{rule_id}: is not needed")
    return problems


def _place(step: PlanStep) -> Place:
    return step.start_day, step.order_in_day


def _check_order(plan: Plan) -> list[str]:
    """What is listed first comes first, and the stages say the same as the steps."""
    problems = []
    places = [_place(step) for step in plan.steps]
    if places != sorted(places):
        problems.append("the steps are not listed in the order in which they are done")
    if [step.number for step in plan.steps] != list(range(1, len(plan.steps) + 1)):
        problems.append("the steps are not numbered one after another")
    problems += [
        f"{step.route}: its order within its day must be 1 or more"
        for step in plan.steps
        if step.order_in_day < 1
    ]
    stages = [((stage.start_day, stage.order_in_day), stage.routes) for stage in plan.stages]
    if stages != [
        (place, tuple(step.route for step in steps))
        for place, steps in groupby(plan.steps, key=_place)
    ]:
        problems.append("the stages do not match the steps")
    return problems


def _check_waiting(
    step: PlanStep, rule: Rule, held: Collection[str], made_by: dict[str, str]
) -> list[str]:
    """Whether the step names what it waits for, and says "do now" only if that is nothing."""
    problems = []
    used = {item for use in step.uses for item in use.items} - set(held)
    if set(step.after) != {made_by.get(item) for item in used}:
        problems.append(f"{rule.id}: the steps it waits for are not the ones it uses")
    if (step.bucket is Bucket.DO_NOW) != requirements_met(rule, held):
        problems.append(f"{rule.id}: is wrongly marked as something to do now or later")
    return problems


def _last_day(ready: dict[str, Place]) -> int:
    return max((day for day, _ in ready.values()), default=0)


def _earliest(
    rules: Iterable[Rule], held: Collection[str]
) -> tuple[dict[str, Place], dict[str, Place]]:
    """Where each route can begin and each item can be used first, by repeated improvement.

    Nothing is available at first except what is held. A route gets a place only from items that
    already have one, so members of a circle never get any.
    """
    rules = list(rules)
    starts: dict[str, Place] = {}
    ready = dict.fromkeys(held, FIRST)
    improved = True
    while improved:
        improved = False
        for rule in rules:
            for place in sorted({FIRST, *ready.values()}):
                if requirements_met(rule, {item for item, at in ready.items() if at <= place}):
                    break
            else:
                continue
            if rule.id in starts and starts[rule.id] <= place:
                continue
            improved = True
            starts[rule.id] = place
            day, order = place
            result = (day, order + 1) if rule.duration.immediate else (day + rule.duration.days, 1)
            ready[rule.obtains] = min(result, ready.get(rule.obtains, result))
    return starts, ready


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
