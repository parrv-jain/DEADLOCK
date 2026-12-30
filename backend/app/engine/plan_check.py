"""Checks a finished plan against the rules, without trusting the optimiser or the scheduler.

It does the steps one by one, in the order in which they are listed. A result counts only after the
step that delivers it, so a circle fails at its first step, whatever the days say. The earliest
places are worked out again in a different way than the scheduler does it. A plan with any problem
must not be shown.

What an application under way still costs is worked out here from the original rule and the case,
not taken from the planner.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date
from itertools import groupby

from app.engine.case import DATASET_OF_MODE, Case, Mode, Ongoing
from app.engine.eligibility import why_excluded
from app.engine.plan_results import Bucket, Plan, PlanStep
from app.engine.reachability import requirements_met
from app.rules.models import RequirementGroup, Rule, RuleSet, RuleStatus, effective_status

Place = tuple[int, int]  # Day, and order within the day.
FIRST: Place = (0, 1)


@dataclass(frozen=True)
class _Work:
    """What a step stands for: a whole application, or what is left of one."""

    id: str
    obtains: str
    requires: tuple[RequirementGroup, ...]
    one_item_per_group: bool
    days: int
    ends_same_day: bool
    fee_paise: int
    fee_lowest_paise: int | None
    visits: int
    time_unknown: bool = False


def _work(rule: Rule, ongoing: Ongoing | None) -> _Work | None:
    """None if the rule leaves its fee, duration or visits open."""
    if rule.fee is None or rule.duration is None or rule.visits is None:
        return None
    if ongoing is None:
        return _Work(
            rule.id, rule.obtains, rule.requires, rule.one_item_per_group,
            rule.duration.days, rule.duration.immediate,
            rule.fee.paise, rule.fee.lowest_paise, rule.visits.count,
        )  # fmt: skip
    unknown = ongoing.days_left is None
    days = 0 if unknown else ongoing.days_left
    return _Work(
        rule.id, rule.obtains, (), rule.one_item_per_group,
        days, days == 0,
        0 if ongoing.fee_paid else rule.fee.paise,
        None if ongoing.fee_paid else rule.fee.lowest_paise,
        max(rule.visits.count - ongoing.visits_done, 0),
        time_unknown=unknown,
    )  # fmt: skip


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

    ongoing = {entry.route: entry for entry in case.in_progress}
    works = {rule_id: _work(rule, ongoing.get(rule_id)) for rule_id, rule in rules.items()}
    if unclear := [rule_id for rule_id, work in works.items() if work is None]:
        return [
            *problems,
            *(f"{rule_id}: its fee, duration or visits are unknown" for rule_id in unclear),
        ]
    problems += _check_order(plan)
    # When each item becomes available, counting only what the rules say.
    held = case.available_at_start
    ready_on = dict.fromkeys(held, 0)
    made_at: dict[str, Place] = {}
    made_by: dict[str, str] = {}
    running = {}  # By document: the application whose result can be waited for.
    for entry in case.in_progress:
        rule = rule_set.rules[entry.route]
        verified = effective_status(rule, today, max_age_days) is RuleStatus.VERIFIED
        if why_excluded(rule, case, verified) is None and requirements_met(rule, held):
            running[rule.obtains] = entry.route
    for step in plan.steps:
        rule, work = rules[step.route], works[step.route]
        place = _place(step)
        if running.get(rule.obtains, rule.id) != rule.id:
            problems.append(f"{rule.id}: another application for {rule.obtains} is in progress")
        if rule.id in ongoing and not requirements_met(rule, held):
            problems.append(f"{rule.id}: is in progress, but what it requires is not held")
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
        if step.start_day < 0 or not requirements_met(work, available):
            problems.append(f"{rule.id}: starts before its requirements are available")
        problems += _check_step(step, work, available)
        problems += _check_progress(step, ongoing.get(rule.id))
        problems += _check_waiting(step, work, held, made_by)
        if rule.obtains not in ready_on:
            ready_on[rule.obtains] = step.start_day + work.days
            made_at[rule.obtains] = place
            made_by[rule.obtains] = rule.id

    for goal in sorted(case.goals - ready_on.keys()):
        if plan.is_complete or goal in plan.goals:
            problems.append(f"goal {goal} is not reached")
    if problems:
        return problems

    problems += _check_totals(plan, list(works.values()))
    problems += _check_unknown_times(plan, works)
    starts, ready = _earliest(works.values(), held)
    for step in plan.steps:
        if starts[step.route] < _place(step):
            problems.append(f"{step.route}: could start earlier")
    goals = case.goals & ready_on.keys()
    for rule_id, work in works.items():
        _, without = _earliest((other for key, other in works.items() if key != rule_id), held)
        # Waiting for an unknown time never makes a plan faster.
        saves_time = not work.time_unknown and _last_day(without) > _last_day(ready)
        if goals <= without.keys() and not saves_time:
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


def _check_progress(step: PlanStep, ongoing: Ongoing | None) -> list[str]:
    """Whether the step says that it is under way exactly if it is, and starts nothing again."""
    shown = step.progress
    if (shown is not None) != (ongoing is not None):
        return [f"{step.route}: is wrongly shown as {'' if shown else 'not '}in progress"]
    if ongoing is None:
        return []
    problems = []
    if (shown.days_left, shown.fee_paid, shown.visits_done) != (
        ongoing.days_left,
        ongoing.fee_paid,
        ongoing.visits_done,
    ):
        problems.append(f"{step.route}: its progress differs from what was reported")
    if _place(step) != FIRST:
        problems.append(f"{step.route}: is in progress, so it cannot start later")
    return problems


def _check_unknown_times(plan: Plan, works: dict[str, _Work]) -> list[str]:
    """Whether every date that rests on an unknown time says so."""
    problems = []
    unknown = {rule_id for rule_id, work in works.items() if work.time_unknown}
    if set(plan.open_ended) != unknown:
        problems.append("the applications of unknown length are not the ones named")
    after = {step.route: set(step.after) for step in plan.steps}

    def waits(route: str) -> bool:
        return any(other in unknown or waits(other) for other in after[route])

    problems += [
        f"{step.route}: does not say correctly whether its dates are open"
        for step in plan.steps
        if step.dates_open != waits(step.route)
    ]
    return problems


def _check_waiting(
    step: PlanStep, rule: _Work, held: Collection[str], made_by: dict[str, str]
) -> list[str]:
    """Whether the step names what it waits for, and says "do now" only if that is nothing."""
    problems = []
    used = {item for use in step.uses for item in use.items} - set(held)
    if set(step.after) != {made_by.get(item) for item in used}:
        problems.append(f"{rule.id}: the steps it waits for are not the ones it uses")
    if step.progress is not None:
        expected = Bucket.IN_PROGRESS
    else:
        expected = Bucket.DO_NOW if requirements_met(rule, held) else Bucket.DO_NEXT
    if step.bucket is not expected:
        problems.append(f"{rule.id}: is wrongly marked as something to do now or later")
    return problems


def _last_day(ready: dict[str, Place]) -> int:
    return max((day for day, _ in ready.values()), default=0)


def _earliest(
    rules: Iterable[_Work], held: Collection[str]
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
            result = (day, order + 1) if rule.ends_same_day else (day + rule.days, 1)
            ready[rule.obtains] = min(result, ready.get(rule.obtains, result))
    return starts, ready


def _check_step(step: PlanStep, rule: _Work, available: set[str]) -> list[str]:
    problems = []
    shown = (step.obtains, step.duration_days, step.fee_paise, step.visits)
    if shown != (rule.obtains, rule.days, rule.fee_paise, rule.visits):
        problems.append(f"{rule.id}: its details differ from the rule")
    # Only a whole application can be called immediate, never what is left of one.
    is_immediate = rule.ends_same_day and step.progress is None
    if (step.is_immediate, step.fee_lowest_paise) != (is_immediate, rule.fee_lowest_paise):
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


def _check_totals(plan: Plan, rules: list[_Work]) -> list[str]:
    expected = {
        "elapsed days": (
            plan.totals.elapsed_days,
            max((step.finish_day for step in plan.steps), default=0),
        ),
        "cost": (plan.totals.cost_paise, sum(rule.fee_paise for rule in rules)),
        "visits": (plan.totals.visits, sum(rule.visits for rule in rules)),
        "processing days": (plan.processing_days, sum(rule.days for rule in rules)),
    }
    return [
        f"total {name} is {shown}, but the actions add up to {actual}"
        for name, (shown, actual) in expected.items()
        if shown != actual
    ]
