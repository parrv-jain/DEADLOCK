"""Thousands of small random cases, compared with a separate definition of the best plan.

Case number n is always the same case. A failure names its number, so it can be repeated with
`problem(n)`. More cases: set RANDOM_PLANS, for example RANDOM_PLANS=20000.
"""

import os
import random
from collections import Counter
from dataclasses import astuple, dataclass

import pytest
from helpers import TODAY, make_rule_set, random_problem, timed_rule
from reference import best_totals, can_be_carried_out, earliest, follows_its_own_order

from app.engine.analysis import analyse
from app.engine.case import Case, Mode
from app.engine.objectives import SINGLE_OBJECTIVES, Objective
from app.engine.optimizer import SolverStatus, select_routes
from app.engine.plan_check import check_plan
from app.engine.plan_results import Outcome
from app.engine.planner import PlanOptions, _Planner, make_plan
from app.rules.models import Rule

CASES = int(os.environ.get("RANDOM_PLANS", 2400))
BLOCKS = 8
CONTEXT = {"mode": Mode.DEMO, "today": TODAY, "max_age_days": 90}
# Which durations a case draws from. 0 comes at once.
DURATIONS = {
    "immediate": (0,),
    "mostly immediate": (0, 0, 0, 1, 4),
    "mixed": (0, 1, 2, 5),
    "takes time": (1, 2, 3, 6),
}


@dataclass(frozen=True)
class Problem:
    rules: list[Rule]
    items: list[str]
    held: frozenset[str]
    goals: frozenset[str]
    kind: str


def problem(number: int) -> Problem:
    kind = list(DURATIONS)[number % len(DURATIONS)]
    shapes, items, held = random_problem(100_000 + number)
    rng = random.Random(number)
    rules = [
        timed_rule(
            shape.id,
            shape.obtains,
            [(group.at_least, " ".join(group.items)) for group in shape.requires],
            days=rng.choice(DURATIONS[kind]),
            fee=rng.choice([0, 0, 50, 100, 1000]),
            visits=rng.randint(0, 3),
            one_item_per_group=shape.one_item_per_group,
        )
        for shape in shapes
    ]
    goals = frozenset(rng.sample(items, rng.randint(1, 3))) - held
    return Problem(rules, items, held, goals, kind)


def obtainable(case: Problem) -> frozenset[str]:
    """By the reference: some choice of routes delivers the item without a circle."""
    return frozenset(
        goal for goal in case.goals if best_totals(case.rules, case.held, [goal]) is not None
    )


def differences(case: Problem) -> list[str]:
    """Everything in which the engine and the reference disagree."""
    rule_set = make_rule_set(*case.rules, extra_items=case.items)
    engine_case = Case(held=case.held, goals=case.goals)
    analysis = analyse(rule_set, engine_case, **CONTEXT)
    planner = _Planner(rule_set, engine_case, analysis, 90, PlanOptions(time_limit_seconds=60))
    reachable = obtainable(case)
    found = []
    if set(planner.targets) != reachable:
        found.append(f"reachable: {planner.targets}, expected {sorted(reachable)}")
    if not reachable:
        return found
    # All four objectives in one go. `make_plan` shows only plans with different totals.
    plans = planner._solve_all(Objective.BALANCED)
    found += planner.problems
    expected = best_totals(case.rules, case.held, reachable)
    by_id = {rule.id: rule for rule in case.rules}
    for objective in Objective:
        plan = plans.get(objective)
        if plan is None:
            found.append(f"{objective}: no plan")
            continue
        if astuple(plan.totals) != expected[objective]:
            found.append(f"{objective}: {astuple(plan.totals)}, expected {expected[objective]}")
        if plan.solver.status is not SolverStatus.OPTIMAL:
            found.append(f"{objective}: not proven")
        if not follows_its_own_order(plan.steps, by_id, case.held):
            found.append(f"{objective}: the steps cannot be done in the order shown")
        chosen = [by_id[step.route] for step in plan.steps]
        if not can_be_carried_out(chosen, case.held):
            found.append(f"{objective}: the steps cannot be done in any order")
    return found


def solver_differences(case: Problem) -> list[str]:
    """The solver alone, with every route and every goal, also those out of reach."""
    is_possible = obtainable(case) == case.goals
    expected = best_totals(case.rules, case.held, case.goals) if is_possible else None
    found = []
    for objective in SINGLE_OBJECTIVES:
        answer = select_routes(case.rules, case.held, case.goals, objective, time_limit_seconds=60)
        wanted = SolverStatus.OPTIMAL if is_possible else SolverStatus.INFEASIBLE
        if answer.report.status is not wanted:
            found.append(f"{objective}: the solver said {answer.report.status}, not {wanted}")
        if answer.route_ids and expected:
            made_by = {r.obtains: r for r in case.rules if r.id in answer.route_ids}
            days = [earliest(goal, made_by, case.held) for goal in case.goals]
            if None in days or max(days) != expected[objective][0]:
                found.append(f"{objective}: its routes take {days}, not {expected[objective][0]}")
    return found


@pytest.mark.parametrize("block", range(BLOCKS))
def test_plans_match_the_reference(block: int):
    seen = Counter()
    for number in range(block, CASES, BLOCKS):
        case = problem(number)
        if not case.goals:
            continue
        assert differences(case) == [], f"problem({number})"
        assert solver_differences(case) == [], f"problem({number})"
        seen["possible" if obtainable(case) == case.goals else "not all possible"] += 1
    # Both kinds must really occur, or the comparison would prove little.
    assert min(seen["possible"], seen["not all possible"]) >= CASES / BLOCKS / 10, seen


def test_the_public_function_gives_the_same_plans():
    """`make_plan` for each objective by itself, twice, on a sample."""
    planned = 0
    for number in range(0, 240, 6):
        case = problem(number)
        if not case.goals:
            continue
        rule_set = make_rule_set(*case.rules, extra_items=case.items)
        backwards = make_rule_set(*reversed(case.rules), extra_items=case.items[::-1])
        engine_case = Case(held=case.held, goals=case.goals)
        reachable = obtainable(case)
        for objective in Objective:
            result = make_plan(rule_set, engine_case, objective, **CONTEXT)
            assert make_plan(backwards, engine_case, objective, **CONTEXT) == result, number
            assert set(result.goals_blocked) == case.goals - reachable, number
            if not reachable:
                assert result.outcome is Outcome.BLOCKED
                continue
            planned += 1
            expected = best_totals(case.rules, case.held, reachable)
            assert astuple(result.plan.totals) == expected[objective], (number, objective)
            for plan in (result.plan, *result.alternatives):
                assert check_plan(plan, rule_set, engine_case, **CONTEXT) == []
    assert planned >= 80
