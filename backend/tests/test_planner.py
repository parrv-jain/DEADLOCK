"""Plans are compared with a separate brute-force optimiser that shares no code with the engine."""

import random
import time
from dataclasses import astuple, replace
from datetime import date
from fractions import Fraction
from itertools import chain, combinations
from pathlib import Path

import pytest
from helpers import TODAY, allows, make_rule, make_rule_set, random_problem
from ortools.sat.python import cp_model

from app.config import BACKEND_DIR
from app.demo import main as demo
from app.engine import optimizer, planner
from app.engine.case import Case, CaseError, Mode
from app.engine.objectives import BalanceScale, Objective, Totals, Weights
from app.engine.optimizer import Selection, SolverReport, SolverStatus, select_routes
from app.engine.plan_check import check_plan
from app.engine.plan_results import Bucket, Outcome, Plan, PlanResult
from app.engine.planner import PlanOptions, make_plan
from app.engine.results import BlockReason, to_json_dict
from app.engine.schedule import without_unneeded
from app.rules.loader import load_rules
from app.rules.models import Rule, RuleSet

FASTEST, CHEAPEST = Objective.FASTEST, Objective.CHEAPEST
FEWEST_VISITS, BALANCED = Objective.FEWEST_VISITS, Objective.BALANCED
CONTEXT = {"mode": Mode.DEMO, "today": TODAY, "max_age_days": 90}
FIXTURES = Path(__file__).parent / "fixtures" / "rules"
LOOP = (make_rule("a", "DOC_A", ["DOC_B"]), make_rule("b", "DOC_B", ["DOC_A"]))


def rule(
    rule_id: str, obtains: str, requires=(), days: int = 1, fee: int = 0, visits: int = 0, **more
) -> Rule:
    return make_rule(
        rule_id,
        obtains,
        requires,
        fee={"paise": fee, "basis": "official"},
        duration={"days": days, "basis": "estimate"},
        visits={"count": visits, "basis": "official"},
        **more,
    )


def make_case(goals: str, held: str = "", refused: str = "", **more) -> Case:
    return Case(
        held=frozenset(held.split()),
        goals=frozenset(goals.split()),
        unavailable_rules=frozenset(refused.split()),
        **more,
    )


def solve(
    rules, goals: str, held: str = "", objective: Objective = FASTEST, options=None, **more
) -> PlanResult:
    rule_set = rules if isinstance(rules, RuleSet) else make_rule_set(*rules)
    case = make_case(goals, held, **more)
    return make_plan(rule_set, case, objective, options=options, **CONTEXT)


def routes(plan: Plan | None) -> list[str]:
    return [step.route for step in plan.steps]


def days(plan: Plan) -> dict[str, tuple[int, int]]:
    return {step.route: (step.start_day, step.finish_day) for step in plan.steps}


# Dependencies and schedule


def test_linear_chain_runs_in_sequence():
    chain_rules = [
        rule("a", "DOC_A", days=2, fee=100, visits=1),
        rule("b", "DOC_B", ["DOC_A"], days=3, fee=200, visits=2),
        rule("c", "DOC_C", ["DOC_B"], days=4),
    ]
    result = solve(chain_rules, "DOC_C")
    plan = result.plan
    assert result.outcome is Outcome.COMPLETE
    assert days(plan) == {"a": (0, 2), "b": (2, 5), "c": (5, 9)}
    assert plan.totals == Totals(9, 300, 3)
    assert plan.processing_days == 9
    assert [step.after for step in plan.steps] == [(), ("a",), ("b",)]
    assert [step.bucket for step in plan.steps] == [Bucket.DO_NOW, Bucket.DO_NEXT, Bucket.DO_NEXT]
    assert [step.is_goal for step in plan.steps] == [False, False, True]
    assert plan.solver.status is SolverStatus.OPTIMAL and plan.solver.tie_breaks_proven


def test_and_needs_every_group_and_runs_in_parallel():
    rules = [
        rule("a", "DOC_A", days=5),
        rule("b", "DOC_B", days=3),
        rule("c", "DOC_C", ["DOC_A", "DOC_B"], days=2),
    ]
    plan = solve(rules, "DOC_C").plan
    assert days(plan) == {"a": (0, 5), "b": (0, 3), "c": (5, 7)}
    assert (plan.totals.elapsed_days, plan.processing_days) == (7, 10)
    assert [(stage.start_day, stage.routes) for stage in plan.stages] == [
        (0, ("b", "a")),
        (5, ("c",)),
    ]


def test_or_uses_only_one_alternative():
    rules = [
        rule("a", "DOC_A", days=5),
        rule("b", "DOC_B", days=3),
        rule("c", "DOC_C", ["DOC_A DOC_B"]),
    ]
    plan = solve(rules, "DOC_C").plan
    assert routes(plan) == ["b", "c"]
    assert plan.steps[1].uses[0].items == ("DOC_B",)


def test_at_least_two_of_three():
    rules = [rule(x.lower(), f"DOC_{x}", days=n) for n, x in enumerate("ABC", start=1)]
    plan = solve([*rules, rule("d", "DOC_D", [(2, "DOC_A DOC_B DOC_C")])], "DOC_D").plan
    assert routes(plan) == ["a", "b", "d"]


def test_one_item_may_fill_two_groups_unless_the_office_refuses_that():
    base = [rule("a", "DOC_A"), rule("b", "DOC_B", fee=500)]
    groups = ["DOC_A DOC_B", "DOC_A DOC_B"]
    shared = solve([*base, rule("c", "DOC_C", groups)], "DOC_C").plan
    assert routes(shared) == ["a", "c"]
    separate = solve([*base, rule("c", "DOC_C", groups, one_item_per_group=True)], "DOC_C").plan
    assert routes(separate) == ["a", "b", "c"]
    assert sorted(use.items for use in separate.steps[-1].uses) == [("DOC_A",), ("DOC_B",)]


def test_shared_prerequisite_is_done_and_paid_once():
    rules = [
        rule("a", "DOC_A", days=4, fee=1000, visits=2),
        rule("b", "DOC_B", ["DOC_A"], fee=10, visits=1),
        rule("c", "DOC_C", ["DOC_A"], fee=20, visits=1),
    ]
    plan = solve(rules, "DOC_B DOC_C").plan
    assert sorted(routes(plan)) == ["a", "b", "c"]
    assert plan.totals == Totals(5, 1030, 4)


def test_goals_can_change_which_shared_route_is_best():
    """B alone is cheapest directly. B and C together are cheapest through A."""
    rules = [
        rule("a", "DOC_A", fee=100),
        rule("b_direct", "DOC_B", fee=90),
        rule("b_via", "DOC_B", ["DOC_A"]),
        rule("c_direct", "DOC_C", fee=90),
        rule("c_via", "DOC_C", ["DOC_A"]),
    ]
    assert routes(solve(rules, "DOC_B", objective=CHEAPEST).plan) == ["b_direct"]
    both = solve(rules, "DOC_B DOC_C", objective=CHEAPEST).plan
    assert routes(both) == ["a", "b_via", "c_via"]


def test_held_items_are_not_applied_for_again():
    rules = [rule("a", "DOC_A"), rule("b", "DOC_B", ["DOC_A"])]
    assert routes(solve(rules, "DOC_A DOC_B", held="DOC_A").plan) == ["b"]
    done = solve(rules, "DOC_A", held="DOC_A")
    assert (done.outcome, done.plan, done.goals_already_held) == (
        Outcome.NOTHING_TO_DO,
        None,
        ("DOC_A",),
    )


def test_confirmed_fact_counts_as_available():
    rules = [rule("a", "DOC_A", ["FACT_KNOWS"])]
    assert routes(solve(rules, "DOC_A", facts={"FACT_KNOWS": True}).plan) == ["a"]
    assert solve(rules, "DOC_A").outcome is Outcome.BLOCKED


# Loops


def test_deadlock_never_gets_a_plan():
    result = solve(LOOP, "DOC_A DOC_B")
    assert (result.outcome, result.plan, result.alternatives) == (Outcome.BLOCKED, None, ())
    assert result.solver_runs == ()
    assert {goal.reason for goal in result.analysis.goals} == {BlockReason.CIRCULAR}
    assert result.analysis.deadlocks
    assert all(goal.unlock_options is not None for goal in result.analysis.goals)


@pytest.mark.parametrize("objective", Objective)
def test_cheap_loop_never_replaces_the_real_way_out(objective: Objective):
    escape = rule("escape", "DOC_A", days=300, fee=10**7, visits=9)
    plan = solve([*LOOP, escape], "DOC_B", objective=objective).plan
    assert routes(plan) == ["escape", "b"]


def test_solver_itself_rejects_self_support():
    """Even without the reachability filter in front of it."""
    selection = select_routes(LOOP, [], ["DOC_A"], FASTEST, time_limit_seconds=5)
    assert selection.route_ids is None
    assert selection.report.status is SolverStatus.INFEASIBLE


def test_route_that_needs_its_own_result_is_no_alternative():
    rules = [
        rule("a_slow", "DOC_A", days=50),
        rule("a_via_b", "DOC_A", ["DOC_B"]),
        rule("b", "DOC_B", ["DOC_A"]),
    ]
    assert routes(solve(rules, "DOC_A").plan) == ["a_slow"]


# Objectives


def plan_choices() -> RuleSet:
    return load_rules(FIXTURES / "plan_choices.yaml", TODAY)


@pytest.mark.parametrize(
    ("objective", "route", "totals"),
    [
        (FASTEST, "c_fast", Totals(7, 215000, 5)),
        (CHEAPEST, "c_cheap", Totals(35, 15000, 4)),
        (FEWEST_VISITS, "c_no_visit", Totals(25, 165000, 2)),
        (BALANCED, "c_balanced", Totals(13, 65000, 3)),
    ],
)
def test_each_objective_has_its_own_best_plan(objective: Objective, route: str, totals: Totals):
    result = solve(plan_choices(), "DOC_C", objective=objective)
    assert routes(result.plan) == ["a", "b", route]
    assert result.plan.totals == totals
    assert result.plan.best_for == (objective,)
    assert len(result.alternatives) == 2
    every_plan = [result.plan, *result.alternatives]
    assert len({plan.totals for plan in every_plan}) == 3
    for plan in every_plan:
        assert check_plan(plan, plan_choices(), make_case("DOC_C"), **CONTEXT) == []


def test_trade_offs_come_from_the_totals():
    result = solve(plan_choices(), "DOC_C", objective=FASTEST)
    assert result.plan.trade_off is None
    assert "28 days slower, Rs 2,000 cheaper and 1 visit fewer" in result.alternatives[0].trade_off


def test_weights_move_the_balanced_plan():
    def best(**weights: int) -> str:
        options = PlanOptions(weights=Weights(**weights))
        result = solve(plan_choices(), "DOC_C", objective=BALANCED, options=options)
        return routes(result.plan)[-1]

    assert best(time=1, cost=0, visits=0) == "c_fast"
    assert best(time=0, cost=1, visits=0) == "c_cheap"
    assert best(time=0, cost=0, visits=1) == "c_no_visit"


@pytest.mark.parametrize("weights", [(0, 0, 0), (-1, 1, 1), (1, 101, 1)])
def test_invalid_weights(weights: tuple[int, int, int]):
    with pytest.raises(ValueError, match="weights must be"):
        Weights(*weights)


def test_huge_fees_do_not_overflow_the_balanced_score():
    rules = [
        rule("fast", "DOC_A", days=1, fee=10**12, visits=50),
        rule("cheap", "DOC_A", days=3000, fee=1, visits=49),
        rule("few", "DOC_A", days=2000, fee=10**11, visits=0),
    ]
    options = PlanOptions(weights=Weights(97, 89, 83))
    result = solve(rules, "DOC_A", objective=BALANCED, options=options)
    assert result.outcome is Outcome.COMPLETE and not result.problems


def test_ties_follow_the_alphabet_whatever_the_input_order():
    rules = [rule(name, "DOC_A", days=3) for name in ("r3", "r1", "r2")]
    for order in (rules, rules[::-1]):
        result = solve(order, "DOC_A")
        assert routes(result.plan) == ["r1"]
        assert result.alternatives == ()
        assert result.plan.best_for == (FASTEST, CHEAPEST, FEWEST_VISITS)


@pytest.mark.parametrize("objective", Objective)
def test_same_input_gives_the_same_result(objective: Objective):
    first = solve(plan_choices(), "DOC_C DOC_D", objective=objective)
    backwards = plan_choices()
    backwards = replace(backwards, rules=dict(reversed(backwards.rules.items())))
    assert solve(backwards, "DOC_C DOC_D", objective=objective) == first


# Eligibility, refusals and blocked goals


def test_unknown_eligibility_keeps_a_route_out():
    condition = [{"fact": "FACT_OK", "equals": True}]
    rules = [
        rule("quick", "DOC_A", days=1, eligibility=condition),
        rule("slow", "DOC_A", days=9),
    ]
    assert routes(solve(rules, "DOC_A").plan) == ["slow"]
    assert routes(solve(rules, "DOC_A", facts={"FACT_OK": False}).plan) == ["slow"]
    assert routes(solve(rules, "DOC_A", facts={"FACT_OK": True}).plan) == ["quick"]
    alone = solve(rules[:1], "DOC_A")
    assert alone.outcome is Outcome.BLOCKED
    assert alone.analysis.goals[0].reason is BlockReason.ELIGIBILITY_UNKNOWN


def test_refusal_switches_to_another_route():
    before = solve(plan_choices(), "DOC_C")
    after = solve(plan_choices(), "DOC_C", refused="c_fast")
    assert routes(before.plan)[-1] == "c_fast"
    assert routes(after.plan)[-1] == "c_balanced"
    assert all("c_fast" not in routes(plan) for plan in (after.plan, *after.alternatives))


def test_refusing_the_only_route_blocks_the_goal():
    result = solve([rule("a", "DOC_A")], "DOC_A", refused="a")
    assert result.outcome is Outcome.BLOCKED
    assert result.analysis.goals[0].reason is BlockReason.ROUTE_REFUSED


def test_partial_plan_is_never_called_complete():
    result = solve([*LOOP, rule("c", "DOC_C")], "DOC_A DOC_C")
    assert result.outcome is Outcome.PARTIAL
    assert result.headline.startswith("Partial plan")
    assert result.goals_blocked == ("DOC_A",)
    assert (result.plan.is_complete, result.plan.goals, routes(result.plan)) == (
        False,
        ("DOC_C",),
        ["c"],
    )
    assert "goal DOC_A is not reached" in check_plan(
        replace(result.plan, is_complete=True),
        make_rule_set(*LOOP, rule("c", "DOC_C")),
        make_case("DOC_A DOC_C"),
        **CONTEXT,
    )


@pytest.mark.parametrize("status", ["draft", "stale"])
def test_unverified_routes_never_enter_a_plan(status: str):
    unverified = make_rule("quick", "DOC_A")
    if status == "draft":
        unverified = unverified.model_copy(update={"status": "draft"})
    else:
        old = unverified.sources[0].model_copy(update={"checked_on": TODAY.replace(year=2025)})
        unverified = unverified.model_copy(update={"sources": (old,)})
    assert routes(solve([unverified, rule("slow", "DOC_A", days=9)], "DOC_A").plan) == ["slow"]
    assert solve([unverified], "DOC_A").outcome is Outcome.BLOCKED


def test_real_rules_without_approval_never_produce_a_plan():
    today = date.today()
    loaded = load_rules(BACKEND_DIR.parent / "rules", today)
    unapproved = {key: rule for key, rule in loaded.rules.items() if rule.status != "verified"}
    assert {rule.status for rule in unapproved.values()} == {"draft", "review_ready"}
    rule_set = replace(loaded, rules=unapproved)
    goals = frozenset(rule.obtains for rule in rule_set.rules.values())
    context = CONTEXT | {"mode": Mode.VERIFIED, "today": today}
    result = make_plan(rule_set, Case(goals=goals), FASTEST, **context)
    assert (result.outcome, result.plan) == (Outcome.BLOCKED, None)
    with pytest.raises(CaseError, match="cannot use the official dataset"):
        make_plan(rule_set, Case(goals=goals), FASTEST, **CONTEXT)


def test_a_plan_needs_a_goal():
    with pytest.raises(CaseError, match="at least one goal"):
        solve(LOOP, "")


@pytest.mark.parametrize("name", ["fee", "duration", "visits"])
def test_unknown_values_never_count_as_zero(name: str):
    incomplete = rule("a", "DOC_A").model_copy(update={name: None})
    with pytest.raises(ValueError, match="unknown for: a"):
        solve([incomplete], "DOC_A")


# Solver answers


def test_no_time_is_not_the_same_as_no_plan():
    result = solve(plan_choices(), "DOC_C", options=PlanOptions(time_limit_seconds=0))
    assert (result.outcome, result.plan) == (Outcome.TIME_LIMIT, None)
    assert not result.goals_blocked
    assert {report.status for _, report in result.solver_runs} == {SolverStatus.UNKNOWN}


def test_unproven_plan_is_not_called_optimal(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(optimizer.STATUS, cp_model.OPTIMAL, SolverStatus.FEASIBLE)
    result = solve(plan_choices(), "DOC_C")
    assert result.outcome is Outcome.COMPLETE
    assert result.plan.solver.status is SolverStatus.FEASIBLE
    assert not result.plan.solver.tie_breaks_proven
    assert result.plan.best_for == ()
    assert any("a better one may exist" in notice for notice in result.notices)


@pytest.mark.parametrize("status", [SolverStatus.INFEASIBLE, SolverStatus.MODEL_INVALID])
@pytest.mark.parametrize("objective", [FASTEST, BALANCED])
def test_impossible_solver_answers_are_errors(
    status: SolverStatus, objective: Objective, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setitem(optimizer.STATUS, cp_model.OPTIMAL, status)
    result = solve(plan_choices(), "DOC_C", objective=objective)
    assert (result.outcome, result.plan) == (Outcome.FAILED, None)
    assert str(status) in result.problems[0]


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        ({"c"}, "wait for each other"),
        ({"a"}, "goal DOC_C is not reached"),
    ],
)
def test_wrong_solver_answer_is_rejected(
    answer: set[str], problem: str, monkeypatch: pytest.MonkeyPatch
):
    report = SolverReport(SolverStatus.OPTIMAL, True, 1, 1, 1.0, 0.0)
    wrong = Selection(frozenset(answer), report)
    monkeypatch.setattr(planner, "select_routes", lambda *_, **__: wrong)
    result = solve([rule("a", "DOC_A"), rule("c", "DOC_C", ["DOC_A"])], "DOC_C")
    assert (result.outcome, result.plan) == (Outcome.FAILED, None)
    assert problem in result.problems[0]


# The plan checker

CHECKED_RULES = make_rule_set(
    rule("a", "DOC_A", days=2, fee=100, visits=1),
    rule("b", "DOC_B", ["DOC_A"], days=3),
    rule("b_other", "DOC_B", ["DOC_A"], days=9),
    rule("extra", "DOC_X"),
    make_rule("draft", "DOC_B").model_copy(update={"status": "draft"}),
)


def change_step(plan: Plan, index: int, **changes) -> Plan:
    steps = list(plan.steps)
    steps[index] = replace(steps[index], **changes)
    return replace(plan, steps=tuple(steps))


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda p: change_step(p, 0, route="ghost"), "ghost: no such route"),
        (lambda p: replace(p, steps=p.steps[1:]), "starts before its requirements"),
        (lambda p: replace(p, steps=p.steps[:1]), "goal DOC_B is not reached"),
        (lambda p: change_step(p, 1, start_day=1, finish_day=4), "starts before its requirements"),
        (lambda p: change_step(p, 1, finish_day=9), "dates do not match"),
        (lambda p: change_step(p, 0, fee_paise=0), "details differ"),
        (lambda p: change_step(p, 1, uses=()), "listed items do not meet"),
        (lambda p: replace(p, steps=(*p.steps, p.steps[0])), "used more than once"),
        (lambda p: change_step(p, 1, route="draft"), "draft: may not be used"),
        (lambda p: replace(p, totals=Totals(4, 100, 1)), "total elapsed days is 4"),
        (lambda p: replace(p, totals=Totals(5, 0, 1)), "total cost is 0"),
        (lambda p: replace(p, totals=Totals(5, 100, 0)), "total visits is 0"),
        (lambda p: replace(p, processing_days=4), "total processing days is 4"),
    ],
)
def test_checker_finds_each_kind_of_mistake(change, problem: str):
    case = make_case("DOC_B")
    plan = make_plan(CHECKED_RULES, case, FASTEST, **CONTEXT).plan
    assert check_plan(plan, CHECKED_RULES, case, **CONTEXT) == []
    assert any(
        problem in found for found in check_plan(change(plan), CHECKED_RULES, case, **CONTEXT)
    )


def test_checker_finds_duplicates_refusals_and_wrong_dataset():
    case = make_case("DOC_B DOC_X")
    plan = make_plan(CHECKED_RULES, case, FASTEST, **CONTEXT).plan
    other = make_plan(CHECKED_RULES, replace(case, unavailable_rules={"b"}), FASTEST, **CONTEXT)

    def problems(plan: Plan, case: Case, **context) -> str:
        return " | ".join(check_plan(plan, CHECKED_RULES, case, **CONTEXT | context))

    both = replace(plan, steps=(*plan.steps, other.plan.steps[-1]))
    assert "two routes obtain the same item" in problems(both, case)
    assert "extra: is not needed" in problems(plan, make_case("DOC_B"))
    assert "b: may not be used" in problems(plan, make_case("DOC_B DOC_X", refused="b"))
    assert "a: DOC_A is already held" in problems(plan, make_case("DOC_B DOC_X", held="DOC_A"))
    assert "cannot use the synthetic dataset" in problems(plan, case, mode=Mode.VERIFIED)


def test_unneeded_chains_are_dropped_completely():
    """Regression: `a` is only there for `b`, and `b` is not needed. Both must go."""
    rules = {
        "a": rule("a", "DOC_A"),
        "b": rule("b", "DOC_B", ["DOC_A"]),
        "c": rule("c", "DOC_C", days=5),
    }
    assert list(without_unneeded(rules, [], ["DOC_C"])) == ["c"]


# Comparison with brute force


def simulate(chosen: tuple[Rule, ...], held: frozenset[str]) -> tuple[dict[str, int], int] | None:
    """Arrival days and elapsed days, one day at a time. None if some route never starts."""
    arrival = dict.fromkeys(held, 0)
    waiting = list(chosen)
    elapsed = 0
    for day in range(sum(rule.duration.days for rule in chosen) + 1):
        available = frozenset(item for item, ready in arrival.items() if ready <= day)
        for candidate in [rule for rule in waiting if allows(rule, available)]:
            waiting.remove(candidate)
            finish = day + candidate.duration.days
            elapsed = max(elapsed, finish)
            arrival[candidate.obtains] = min(finish, arrival.get(candidate.obtains, finish))
    return None if waiting else (arrival, elapsed)


def brute_force(rules: list[Rule], held: frozenset[str], goals: frozenset[str]) -> dict:
    """The best (days, paise, visits) for each objective, over every subset of the routes."""
    found = set()
    for chosen in chain.from_iterable(combinations(rules, n) for n in range(len(rules) + 1)):
        outcome = simulate(chosen, held)
        if outcome and goals <= outcome[0].keys():
            cost = sum(rule.fee.paise for rule in chosen)
            found.add((outcome[1], cost, sum(rule.visits.count for rule in chosen)))
    best = {
        FASTEST: min(found),
        CHEAPEST: min(found, key=lambda t: (t[1], t[0], t[2])),
        FEWEST_VISITS: min(found, key=lambda t: (t[2], t[0], t[1])),
    }
    columns = list(zip(*best.values(), strict=True))

    def score(option: tuple[int, int, int]) -> Fraction:
        return sum(
            Fraction(value - min(column), max(1, max(column) - min(column)))
            for value, column in zip(option, columns, strict=True)
        )

    return best | {BALANCED: min(found, key=lambda option: (score(option), option))}


def priced_problem(seed: int) -> tuple[list[Rule], list[str], frozenset[str]]:
    rules, items, held = random_problem(seed)
    rng = random.Random(seed)
    priced = [
        rule(
            old.id,
            old.obtains,
            [(group.at_least, " ".join(group.items)) for group in old.requires],
            days=rng.randint(1, 6),
            fee=rng.choice([0, 0, 50, 100, 1000]),
            visits=rng.randint(0, 3),
            one_item_per_group=old.one_item_per_group,
        )
        for old in rules
    ]
    return priced, items, held


@pytest.mark.parametrize("block", range(4))
def test_optimiser_matches_brute_force(block: int):
    planned = 0
    for seed in range(block * 40, block * 40 + 40):
        rules, items, held = priced_problem(seed)
        rule_set = make_rule_set(*rules, extra_items=items)
        goals = frozenset(random.Random(seed).sample(items, 2)) - held
        case = Case(held=held, goals=goals)
        results = {o: make_plan(rule_set, case, o, **CONTEXT) for o in Objective} if goals else {}
        targets = goals & {item for r in results.values() if r.plan for item in r.plan.goals}
        if not targets:
            assert all(r.outcome is Outcome.BLOCKED for r in results.values())
            continue
        planned += 1
        expected = brute_force(rules, held, targets)
        for objective, result in results.items():
            assert astuple(result.plan.totals) == expected[objective], (seed, objective)
            assert result.plan.solver.status is SolverStatus.OPTIMAL
            for plan in (result.plan, *result.alternatives):
                assert check_plan(plan, rule_set, case, **CONTEXT) == []
    assert planned >= 10  # Otherwise the comparison proves little.


def test_blocked_goals_match_brute_force():
    """A goal is left out of the plan exactly when no subset of routes reaches it."""
    for seed in range(200, 260):
        rules, items, held = priced_problem(seed)
        goals = frozenset(items) - held
        result = make_plan(
            make_rule_set(*rules, extra_items=items),
            Case(held=held, goals=goals),
            FASTEST,
            **CONTEXT,
        )
        subsets = chain.from_iterable(combinations(rules, n) for n in range(len(rules) + 1))
        outcomes = [outcome for chosen in subsets if (outcome := simulate(chosen, held))]
        reachable = {item for arrival, _ in outcomes for item in arrival}
        assert set(result.goals_blocked) == goals - reachable, seed


# Size, output and demo


def layered_graph(size: int) -> list[Rule]:
    """Three routes per item, each needing up to two of the six items before it."""
    rng = random.Random(7)
    rules = []
    for number in range(size):
        earlier = [f"DOC_{n}" for n in range(max(0, number - 6), number)]
        for option in range(3):
            needs = {rng.choice(earlier) for _ in range(min(2, len(earlier)))}
            rules.append(
                rule(
                    f"r{number}_{option}",
                    f"DOC_{number}",
                    sorted(needs),
                    days=rng.randint(1, 30),
                    fee=rng.randint(0, 500) * 100,
                    visits=rng.randint(0, 3),
                )
            )
    return rules


def test_larger_graph_is_solved_to_the_optimum():
    rules = layered_graph(20)
    options = PlanOptions(time_limit_seconds=60)
    result = solve(rules, "DOC_17 DOC_18 DOC_19", options=options)
    # Applications never compete for anything, so the earliest dates follow a simple recursion.
    earliest: dict[str, int] = {}
    for route in rules:
        ready = max((earliest[group.items[0]] for group in route.requires), default=0)
        finish = ready + route.duration.days
        earliest[route.obtains] = min(finish, earliest.get(route.obtains, finish))
    assert result.outcome is Outcome.COMPLETE
    assert {report.status for _, report in result.solver_runs} == {SolverStatus.OPTIMAL}
    assert result.plan.totals.elapsed_days == max(earliest[f"DOC_{n}"] for n in (17, 18, 19))


def test_very_large_graph_stops_in_time_and_stays_honest():
    started = time.perf_counter()
    options = PlanOptions(time_limit_seconds=3)
    result = solve(layered_graph(60), "DOC_57 DOC_58 DOC_59", options=options)
    assert time.perf_counter() - started < 20
    assert result.outcome in (Outcome.COMPLETE, Outcome.TIME_LIMIT)
    assert result.problems == ()
    assert (result.plan is None) == (result.outcome is Outcome.TIME_LIMIT)
    statuses = {report.status for _, report in result.solver_runs}
    assert statuses <= {SolverStatus.OPTIMAL, SolverStatus.FEASIBLE, SolverStatus.UNKNOWN}


def test_result_becomes_plain_json():
    data = to_json_dict(solve(plan_choices(), "DOC_C", objective=BALANCED))
    step = data["plan"]["steps"][0]
    assert step["sources"][0]["url"] == "https://example.invalid/synthetic"
    assert (step["rule_status"], step["fee_basis"]) == ("verified", "estimate")
    assert data["plan"]["solver"]["status"] == "optimal"
    assert data["balance"]["weights"] == {"time": 1, "cost": 1, "visits": 1}
    assert data["dataset"] == "synthetic"


def test_balance_scale_keeps_whole_numbers():
    plans = [Totals(7, 200, 5), Totals(35, 0, 4), Totals(25, 150, 2)]
    scale = BalanceScale.from_plans(plans, Weights(), proven=True)
    assert (scale.best, scale.spread) == (Totals(7, 0, 2), Totals(28, 200, 3))
    assert scale.coefficients() == (150, 21, 1400)


def test_demo_shows_plans(capsys: pytest.CaptureFixture[str]):
    assert demo(["plan_choices", "--plan", "fastest"]) == 0
    output = capsys.readouterr().out
    for text in ("synthetic dataset", "MAIN PLAN (fastest)", "ALTERNATIVE 2", "in parallel"):
        assert text in output
    assert demo(["plan_choices", "--plan", "fastest", "--time-limit", "0"]) == 0
    assert "TIME_LIMIT" in capsys.readouterr().out
    assert demo(["deadlock", "--plan", "cheapest"]) == 0
    assert "MAIN PLAN" not in capsys.readouterr().out
