"""Results that come on the same day. Order must hold without any time passing.

Written before the implementation. The circles below are all accepted by an optimiser that only
knows about time, see `test_plan_mutations.py`.
"""

import json
from dataclasses import astuple, replace
from pathlib import Path

import pytest
from demo_record import RECORD_FILE, RECORDED, answers
from helpers import TODAY, make_rule, make_rule_set, timed_rule
from mutations import MUTATIONS, Mutation
from reference import can_be_carried_out, follows_its_own_order

from app.config import BACKEND_DIR
from app.engine.case import Case, Mode
from app.engine.compare import compare_plans
from app.engine.objectives import BalanceScale, Objective, Totals, Weights
from app.engine.optimizer import SolverReport, SolverStatus, _Problem, select_routes
from app.engine.plan_check import check_plan
from app.engine.plan_results import Bucket, Outcome, Plan, PlanResult, PlanStep, Stage, Use
from app.engine.planner import PlanOptions, make_plan
from app.engine.results import BlockReason
from app.engine.schedule import build_schedule, without_unneeded
from app.rules.models import RuleStatus
from app.services.catalogue import get_catalogue

FASTEST, CHEAPEST = Objective.FASTEST, Objective.CHEAPEST
CONTEXT = {"mode": Mode.DEMO, "today": TODAY, "max_age_days": 90}
rule = timed_rule


def make_case(goals: str, held: str = "", refused: str = "", **more) -> Case:
    return Case(
        held=frozenset(held.split()),
        goals=frozenset(goals.split()),
        unavailable_rules=frozenset(refused.split()),
        **more,
    )


def solve(rules, goals: str, objective: Objective = FASTEST, options=None, **case) -> PlanResult:
    """Every plan that comes back is also followed step by step, outside the engine."""
    result = make_plan(
        make_rule_set(*rules), make_case(goals, **case), objective, options=options, **CONTEXT
    )
    by_id = {rule.id: rule for rule in rules}
    held = set(case.get("held", "").split())
    for plan in (result.plan, *result.alternatives):
        assert plan is None or follows_its_own_order(plan.steps, by_id, held)
    return result


def when(plan: Plan) -> dict[str, tuple[int, int, int]]:
    """Start day, order within that day, finish day."""
    return {s.route: (s.start_day, s.order_in_day, s.finish_day) for s in plan.steps}


# Circles. The solver is asked directly, without the reachability filter in front of it.

CIRCLES = {
    "two items": [rule("a", "DOC_A", ["DOC_B"]), rule("b", "DOC_B", ["DOC_A"])],
    "three items": [
        rule("a", "DOC_A", ["DOC_B"]),
        rule("b", "DOC_B", ["DOC_C"]),
        rule("c", "DOC_C", ["DOC_A"]),
    ],
    "five items": [
        rule(f"r{n}", f"DOC_{x}", [f"DOC_{'ABCDE'[(n + 1) % 5]}"]) for n, x in enumerate("ABCDE")
    ],
    "one step takes time": [rule("a", "DOC_A", ["DOC_B"]), rule("b", "DOC_B", ["DOC_A"], days=1)],
    "every step takes time": [
        rule("a", "DOC_A", ["DOC_B"], days=2),
        rule("b", "DOC_B", ["DOC_A"], days=1),
    ],
    "both sides of an OR lead back": [
        rule("a", "DOC_A", ["DOC_B DOC_C"]),
        rule("b", "DOC_B", ["DOC_A"]),
        rule("c", "DOC_C", ["DOC_A"]),
    ],
    "AND of ORs leads back": [
        rule("free", "DOC_X"),
        rule("a", "DOC_A", ["DOC_X DOC_B", "DOC_B DOC_C"]),
        rule("b", "DOC_B", ["DOC_A DOC_C"]),
        rule("c", "DOC_C", ["DOC_X", "DOC_A DOC_B"]),
    ],
    "2 of 3, where only one is free": [
        rule("free", "DOC_X"),
        rule("a", "DOC_A", [(2, "DOC_X DOC_B DOC_C")]),
        rule("b", "DOC_B", ["DOC_A"]),
        rule("c", "DOC_C", ["DOC_A"]),
    ],
    "two circles sharing an item": [
        rule("a", "DOC_A", ["DOC_B", "DOC_C"]),
        rule("b", "DOC_B", ["DOC_A"]),
        rule("c", "DOC_C", ["DOC_A"]),
    ],
    "an alternative that is itself in the circle": [
        rule("a1", "DOC_A", ["DOC_B"]),
        rule("a2", "DOC_A", ["DOC_C"]),
        rule("b", "DOC_B", ["DOC_A"]),
        rule("c", "DOC_C", ["DOC_B"]),
    ],
}


@pytest.mark.parametrize("objective", [FASTEST, CHEAPEST, Objective.FEWEST_VISITS])
@pytest.mark.parametrize("name", CIRCLES)
def test_a_circle_is_proven_impossible(name: str, objective: Objective):
    rules = CIRCLES[name]
    selection = select_routes(rules, [], ["DOC_A"], objective, time_limit_seconds=5)
    assert selection.route_ids is None
    assert selection.report.status is SolverStatus.INFEASIBLE
    blocked = solve(rules, "DOC_A")
    assert (blocked.outcome, blocked.plan) == (Outcome.BLOCKED, None)
    assert blocked.analysis.goals[0].reason is BlockReason.CIRCULAR


def test_a_route_can_never_use_its_own_result():
    """The rule format refuses it, so the check is bypassed here."""
    own = rule("a", "DOC_A", ["DOC_B"])
    group = own.requires[0].model_copy(update={"items": ("DOC_A",)})
    own = own.model_copy(update={"requires": (group,)})
    selection = select_routes([own], [], ["DOC_A"], FASTEST, time_limit_seconds=5)
    assert selection.report.status is SolverStatus.INFEASIBLE
    assert build_schedule([own], []) is None


@pytest.mark.parametrize("name", CIRCLES)
def test_a_circle_has_no_schedule(name: str):
    rules = CIRCLES[name]
    assert build_schedule(rules, []) is None
    assert not can_be_carried_out(rules, [])


@pytest.mark.parametrize("objective", Objective)
@pytest.mark.parametrize("name", CIRCLES)
def test_a_free_circle_never_replaces_the_costly_way_out(name: str, objective: Objective):
    """Everything in the circle is free and immediate. The way in is slow, dear and tiresome."""
    escape = rule("escape", "DOC_A", days=300, fee=10**7, visits=9)
    plan = solve([*CIRCLES[name], escape], "DOC_A DOC_B", objective).plan
    assert plan.steps[0].route in ("escape", "free")
    assert "escape" in when(plan)
    assert plan.totals.cost_paise == 10**7


def test_a_document_already_held_opens_a_circle():
    plan = solve(CIRCLES["three items"], "DOC_A", held="DOC_C").plan
    assert when(plan) == {"b": (0, 1, 0), "a": (0, 2, 0)}


def test_routes_that_were_not_chosen_impose_no_order():
    """A comes first here, although an unused route to A needs B."""
    rules = [
        rule("a_direct", "DOC_A", fee=1),
        rule("a_via_b", "DOC_A", ["DOC_B"], fee=500),
        rule("b_via_a", "DOC_B", ["DOC_A"], fee=1),
        rule("b_direct", "DOC_B", fee=500),
    ]
    plan = solve(rules, "DOC_A DOC_B", CHEAPEST).plan
    assert when(plan) == {"a_direct": (0, 1, 0), "b_via_a": (0, 2, 0)}
    other = solve(rules, "DOC_A DOC_B", CHEAPEST, refused="a_direct").plan
    assert when(other) == {"b_direct": (0, 1, 0), "a_via_b": (0, 2, 0)}


def test_an_item_that_is_only_an_unused_option_imposes_no_order():
    """B may use A or X. It uses X, so A may still use B, even though B lists A."""
    rules = [
        rule("x", "DOC_X"),
        rule("b", "DOC_B", ["DOC_A DOC_X"]),
        rule("a", "DOC_A", ["DOC_B"]),
    ]
    plan = solve(rules, "DOC_A").plan
    assert when(plan) == {"x": (0, 1, 0), "b": (0, 2, 0), "a": (0, 3, 0)}
    assert plan.steps[1].uses[0].items == ("DOC_X",)


# Chains


def test_a_single_immediate_step():
    result = solve([rule("a", "DOC_A", fee=500, visits=1)], "DOC_A")
    plan = result.plan
    assert result.outcome is Outcome.COMPLETE
    assert when(plan) == {"a": (0, 1, 0)}
    assert (plan.totals, plan.processing_days) == (Totals(0, 500, 1), 0)
    assert plan.solver.status is SolverStatus.OPTIMAL


def test_an_immediate_chain_finishes_on_day_0_in_order():
    rules = [
        rule("z", "DOC_A", fee=100, visits=1),
        rule("m", "DOC_B", ["DOC_A"], fee=200),
        rule("a", "DOC_C", ["DOC_B"], visits=2),
    ]
    plan = solve(rules, "DOC_C").plan
    assert when(plan) == {"z": (0, 1, 0), "m": (0, 2, 0), "a": (0, 3, 0)}
    assert [step.number for step in plan.steps] == [1, 2, 3]
    assert [step.after for step in plan.steps] == [(), ("z",), ("m",)]
    assert plan.totals == Totals(0, 300, 3)
    # Do now means that everything it needs is held, not that it could happen today.
    assert [step.bucket for step in plan.steps] == [Bucket.DO_NOW, Bucket.DO_NEXT, Bucket.DO_NEXT]


def test_independent_immediate_steps_can_be_done_together():
    rules = [rule(name.lower(), f"DOC_{name}") for name in "ABC"]
    rules.append(rule("d", "DOC_D", ["DOC_A", "DOC_B", "DOC_C"]))
    plan = solve(rules, "DOC_D").plan
    assert plan.stages == (Stage(0, 1, ("a", "b", "c")), Stage(0, 2, ("d",)))
    assert plan.steps[-1].after == ("a", "b", "c")


def test_immediate_then_a_step_that_takes_days():
    rules = [rule("a", "DOC_A"), rule("b", "DOC_B", ["DOC_A"], days=3)]
    plan = solve(rules, "DOC_B").plan
    assert when(plan) == {"a": (0, 1, 0), "b": (0, 2, 3)}
    assert plan.totals.elapsed_days == 3


def test_a_step_that_takes_days_then_immediate():
    rules = [rule("a", "DOC_A", days=3), rule("b", "DOC_B", ["DOC_A"])]
    plan = solve(rules, "DOC_B").plan
    assert when(plan) == {"a": (0, 1, 3), "b": (3, 1, 3)}
    assert (plan.totals.elapsed_days, plan.processing_days) == (3, 3)


def test_a_mixed_chain():
    rules = [
        rule("a", "DOC_A"),
        rule("b", "DOC_B", ["DOC_A"], days=2),
        rule("c", "DOC_C", ["DOC_B"]),
        rule("d", "DOC_D", ["DOC_C"]),
        rule("e", "DOC_E", ["DOC_D"], days=5),
    ]
    plan = solve(rules, "DOC_E").plan
    assert when(plan) == {
        "a": (0, 1, 0), "b": (0, 2, 2), "c": (2, 1, 2), "d": (2, 2, 2), "e": (2, 3, 7),
    }  # fmt: skip
    assert [(stage.start_day, stage.order_in_day) for stage in plan.stages] == [
        (0, 1), (0, 2), (2, 1), (2, 2), (2, 3),
    ]  # fmt: skip


def test_order_within_a_day_starts_again_every_day():
    """C waits for a result of day 2 and for an immediate one of the same day."""
    rules = [
        rule("slow", "DOC_A", days=2),
        rule("quick", "DOC_B", ["DOC_A"]),
        rule("c", "DOC_C", ["DOC_A", "DOC_B"]),
        rule("early", "DOC_D"),
    ]
    plan = solve(rules, "DOC_C DOC_D").plan
    assert when(plan) == {
        "early": (0, 1, 0), "slow": (0, 1, 2), "quick": (2, 1, 2), "c": (2, 2, 2),
    }  # fmt: skip


def test_two_of_three_and_one_item_per_group():
    singles = [
        rule(x.lower(), f"DOC_{x}", fee=fee) for x, fee in zip("ABC", (5, 1, 2), strict=True)
    ]
    chosen = solve([*singles, rule("d", "DOC_D", [(2, "DOC_A DOC_B DOC_C")])], "DOC_D").plan
    assert set(when(chosen)) == {"b", "c", "d"}
    groups = ["DOC_A DOC_B", "DOC_A DOC_B"]
    shared = solve([*singles, rule("d", "DOC_D", groups)], "DOC_D").plan
    assert set(when(shared)) == {"b", "d"}
    strict = rule("d", "DOC_D", groups, one_item_per_group=True)
    separate = solve([*singles, strict], "DOC_D").plan
    assert set(when(separate)) == {"a", "b", "d"}


def test_a_shared_immediate_prerequisite_is_paid_once():
    rules = [
        rule("a", "DOC_A", fee=1000, visits=2),
        rule("b", "DOC_B", ["DOC_A"], fee=10, visits=1),
        rule("c", "DOC_C", ["DOC_A"], fee=20, visits=1, days=4),
    ]
    assert solve(rules, "DOC_B DOC_C").plan.totals == Totals(4, 1030, 4)


# Objectives


@pytest.mark.parametrize(
    ("objective", "chosen", "totals"),
    [
        (FASTEST, "now", Totals(0, 9000, 3)),
        (CHEAPEST, "cheap", Totals(30, 0, 2)),
        (Objective.FEWEST_VISITS, "online", Totals(12, 7000, 0)),
        (Objective.BALANCED, "middle", Totals(5, 1500, 1)),
    ],
)
def test_each_objective_with_a_plan_that_takes_no_days(objective, chosen: str, totals: Totals):
    rules = [
        rule("now", "DOC_A", fee=9000, visits=3),
        rule("cheap", "DOC_A", days=30, visits=2),
        rule("online", "DOC_A", days=12, fee=7000),
        rule("middle", "DOC_A", days=5, fee=1500, visits=1),
    ]
    result = solve(rules, "DOC_A", objective)
    assert (list(when(result.plan)), result.plan.totals) == ([chosen], totals)
    assert result.plan.solver.status is SolverStatus.OPTIMAL


def test_a_balance_between_plans_that_all_take_no_days():
    rules = [rule("dear", "DOC_A", fee=900), rule("far", "DOC_A", visits=2)]
    result = solve(rules, "DOC_A", Objective.BALANCED)
    assert result.balance.spread.elapsed_days == 1  # Never zero, so nothing is divided by it.
    assert result.plan.totals.elapsed_days == 0
    scale = BalanceScale.from_plans([Totals(0, 0, 0)] * 3, Weights(), proven=True)
    assert astuple(scale.spread) == (1, 1, 1) and scale.score(Totals(0, 0, 0)) == 0


def test_free_steps_that_no_goal_needs_are_left_out():
    chosen = [rule("a", "DOC_A"), rule("b", "DOC_B", ["DOC_A"]), rule("c", "DOC_C")]
    rules = {r.id: r for r in chosen}
    assert set(when(solve(rules.values(), "DOC_B").plan)) == {"a", "b"}
    assert set(without_unneeded(rules, [], ["DOC_B"])) == {"a", "b"}


def test_ties_do_not_depend_on_the_order_of_the_rules():
    rules = [
        *(rule(name, "DOC_A") for name in ("r3", "r1", "r2")),
        rule("b", "DOC_B", ["DOC_A"]),
        rule("a", "DOC_C", ["DOC_A"]),
    ]
    results = [solve(order, "DOC_B DOC_C") for order in (rules, rules[::-1], rules[2:] + rules[:2])]
    assert results[0] == results[1] == results[2]
    assert when(results[0].plan) == {"r1": (0, 1, 0), "a": (0, 2, 0), "b": (0, 2, 0)}


def test_a_partial_plan_with_immediate_steps():
    result = solve([*CIRCLES["two items"], rule("c", "DOC_C")], "DOC_A DOC_C")
    assert (result.outcome, list(when(result.plan))) == (Outcome.PARTIAL, ["c"])
    assert result.goals_blocked == ("DOC_A",)


def test_no_time_to_search_is_not_called_impossible():
    options = PlanOptions(time_limit_seconds=0)
    result = solve([rule("a", "DOC_A")], "DOC_A", options=options)
    assert (result.outcome, result.plan) == (Outcome.TIME_LIMIT, None)
    assert {report.status for _, report in result.solver_runs} == {SolverStatus.UNKNOWN}


def test_an_unknown_time_is_never_taken_for_no_time():
    unknown = make_rule("a", "DOC_A").model_copy(update={"duration": None})
    with pytest.raises(ValueError, match="unknown for: a"):
        solve([unknown], "DOC_A")


# The checker. These plans are made by hand, the way a broken optimiser would make them.


def hand_made(rules, steps: list[tuple], goals: str, order: tuple[int, ...] | None = None) -> Plan:
    """`steps` are (route, start day, order in day, items used). All totals are right."""
    by_id = {r.id: r for r in rules}
    made_by = {by_id[route].obtains: route for route, *_ in steps}
    made = []
    for number, (route, start, turn, used) in enumerate(steps, start=1):
        r = by_id[route]
        after = tuple(sorted({made_by[item] for item in used.split() if item in made_by}))
        made.append(
            PlanStep(
                number=number, route=route, title=r.title, office=r.office, obtains=r.obtains,
                bucket=Bucket.DO_NEXT if after else Bucket.DO_NOW,
                start_day=start, order_in_day=turn, finish_day=start + r.duration.days,
                duration_days=r.duration.days, duration_basis=r.duration.basis,
                is_immediate=r.duration.immediate, fee_paise=r.fee.paise,
                fee_lowest_paise=None, fee_basis=r.fee.basis, visits=r.visits.count,
                visits_basis=r.visits.basis,
                uses=tuple(Use(None, (item,)) for item in used.split()),
                after=after, is_goal=r.obtains in goals.split(), instructions=(), limitations=(),
                sources=r.sources, rule_status=RuleStatus.VERIFIED, explanation="",
            )
        )  # fmt: skip
    chosen = [by_id[route] for route, *_ in steps]
    places = sorted({(step.start_day, step.order_in_day) for step in made})
    return Plan(
        objective=FASTEST, best_for=(), is_complete=True, goals=tuple(goals.split()),
        steps=tuple(made),
        stages=tuple(
            Stage(*place, tuple(s.route for s in made if (s.start_day, s.order_in_day) == place))
            for place in places
        ),
        totals=Totals(
            max(step.finish_day for step in made),
            sum(r.fee.paise for r in chosen),
            sum(r.visits.count for r in chosen),
        ),
        processing_days=sum(r.duration.days for r in chosen), estimated=(),
        solver=SolverReport(SolverStatus.OPTIMAL, True, 0, 0, 1.0, 0.0), summary="", trade_off=None,
    )  # fmt: skip


def problems(rules, steps: list[tuple], goals: str, held: str = "") -> str:
    plan = hand_made(rules, steps, goals)
    return " | ".join(check_plan(plan, make_rule_set(*rules), make_case(goals, held), **CONTEXT))


CHAIN = [
    rule("a", "DOC_A"),
    rule("b", "DOC_B", ["DOC_A"]),
    rule("c", "DOC_C", ["DOC_B"], days=2),
    rule("d", "DOC_D", ["DOC_C"]),
]
RIGHT = [("a", 0, 1, ""), ("b", 0, 2, "DOC_A"), ("c", 0, 3, "DOC_B"), ("d", 2, 1, "DOC_C")]


def test_the_checker_accepts_a_right_plan():
    assert problems(CHAIN, RIGHT, "DOC_D") == ""


@pytest.mark.parametrize(
    "steps",
    [
        [("a", 0, 1, "DOC_B"), ("b", 0, 1, "DOC_A")],
        [("a", 0, 1, "DOC_B"), ("b", 0, 2, "DOC_A")],
        [("a", 0, 2, "DOC_B"), ("b", 0, 1, "DOC_A")],
        [("b", 0, 1, "DOC_A"), ("a", 0, 2, "DOC_B")],
        [("a", 5, 1, "DOC_B"), ("b", 5, 2, "DOC_A")],
    ],
)
def test_the_checker_rejects_a_same_day_circle(steps: list[tuple]):
    found = problems(CIRCLES["two items"], steps, "DOC_A DOC_B")
    assert "starts before its requirements" in found


def test_the_checker_rejects_an_immediate_step_that_nobody_needs():
    """It costs neither time nor money, but it is still work."""
    rules = [*CHAIN, rule("extra", "DOC_X")]
    steps = [("a", 0, 1, ""), ("extra", 0, 1, ""), ("b", 0, 2, "DOC_A")]
    assert problems(rules, steps, "DOC_B") == "extra: is not needed"


def test_the_checker_rejects_a_longer_circle():
    steps = [("a", 0, 1, "DOC_B"), ("b", 0, 1, "DOC_C"), ("c", 0, 1, "DOC_A")]
    assert "starts before its requirements" in problems(CIRCLES["three items"], steps, "DOC_A")


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        # B before A, although both are on day 0.
        ([("b", 0, 1, "DOC_A"), ("a", 0, 2, ""), *RIGHT[2:]], "starts before its requirements"),
        # At the same time as the step it needs.
        ([RIGHT[0], ("b", 0, 1, "DOC_A"), *RIGHT[2:]], "starts before its requirements"),
        # Listed in the right order, with the wrong number for the day.
        ([("a", 0, 2, ""), ("b", 0, 1, "DOC_A"), *RIGHT[2:]], "not listed in the order"),
        ([*RIGHT[:3], ("d", 1, 1, "DOC_C")], "starts before its requirements"),
        ([*RIGHT[:3], ("d", 3, 1, "DOC_C")], "could start earlier"),
        ([*RIGHT[:3], ("d", 2, 2, "DOC_C")], "could start earlier"),
        ([("a", 0, 0, ""), *RIGHT[1:]], "order within its day"),
    ],
)
def test_the_checker_finds_a_wrong_order(change: list[tuple], problem: str):
    assert problem in problems(CHAIN, change, "DOC_D")


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda p: replace(p, stages=p.stages[::-1]), "stages do not match"),
        (lambda p: replace(p, stages=(Stage(0, 1, ("a", "b", "c", "d")),)), "stages do not match"),
        (lambda p: step(p, 1, after=()), "steps it waits for"),
        (lambda p: step(p, 1, after=("c",)), "steps it waits for"),
        (lambda p: step(p, 1, bucket=Bucket.DO_NOW), "do now"),
        (lambda p: step(p, 0, bucket=Bucket.DO_NEXT), "do now"),
        (lambda p: step(p, 1, number=7), "numbered"),
        (lambda p: step(p, 1, is_immediate=False), "labels differ"),
        (lambda p: step(p, 1, duration_days=1, finish_day=1), "details differ"),
        (lambda p: replace(p, totals=Totals(1, 0, 0)), "total elapsed days is 1"),
        (lambda p: replace(p, processing_days=4), "total processing days is 4"),
    ],
)
def test_the_checker_finds_wrong_labels(change, problem: str):
    plan = change(hand_made(CHAIN, RIGHT, "DOC_D"))
    found = check_plan(plan, make_rule_set(*CHAIN), make_case("DOC_D"), **CONTEXT)
    assert any(problem in entry for entry in found), found


def step(plan: Plan, index: int, **changes) -> Plan:
    steps = list(plan.steps)
    steps[index] = replace(steps[index], **changes)
    return replace(plan, steps=tuple(steps))


# After something happened

REPLAN = [
    rule("a", "DOC_A", fee=100, visits=1),
    rule("a_slow", "DOC_A", days=6),
    rule("b", "DOC_B", ["DOC_A"]),
    rule("c", "DOC_C", ["DOC_B"]),
    rule("c_alone", "DOC_C", days=9, fee=50),
]


def test_a_finished_immediate_step_is_not_repeated():
    before = solve(REPLAN, "DOC_C")
    after = solve(REPLAN, "DOC_C", held="DOC_A")
    assert when(before.plan) == {"a": (0, 1, 0), "b": (0, 2, 0), "c": (0, 3, 0)}
    assert when(after.plan) == {"b": (0, 1, 0), "c": (0, 2, 0)}
    assert after.plan.totals == Totals(0, 0, 0)
    changes = compare_plans(before, after)
    assert [action.route for action in changes.removed_actions] == ["a"]
    assert not changes.order_changed
    # Still the same day, but one place earlier in it, and B can now be done.
    moves = {
        m.route: (m.order_in_day_before, m.order_in_day_after, m.bucket_after)
        for m in changes.moved_actions
    }
    assert moves == {"b": (2, 1, Bucket.DO_NOW), "c": (3, 2, Bucket.DO_NEXT)}
    assert {(m.start_day_before, m.start_day_after) for m in changes.moved_actions} == {(0, 0)}


def test_a_refused_immediate_route_supports_nothing():
    after = solve(REPLAN, "DOC_C", refused="a")
    assert when(after.plan) == {"a_slow": (0, 1, 6), "b": (6, 1, 6), "c": (6, 2, 6)}
    both = solve(REPLAN, "DOC_C", refused="a a_slow")
    assert when(both.plan) == {"c_alone": (0, 1, 9)}
    changes = compare_plans(solve(REPLAN, "DOC_C"), after)
    assert (changes.remaining_days.before, changes.remaining_days.change) == (0, 6)


def test_a_found_document_unlocks_steps_of_the_same_day():
    circle = CIRCLES["three items"]
    before, after = solve(circle, "DOC_A"), solve(circle, "DOC_A", held="DOC_B")
    assert before.outcome is Outcome.BLOCKED
    assert when(after.plan) == {"a": (0, 1, 0)}
    assert compare_plans(before, after).goals_unlocked == ("DOC_A",)


def test_swapped_order_within_a_day_is_reported():
    rules = [
        rule("a_first", "DOC_A"),
        rule("b_after_a", "DOC_B", ["DOC_A DOC_X"]),
        rule("c", "DOC_C", ["DOC_Y"]),
        rule("y", "DOC_Y"),
    ]
    before = solve(rules, "DOC_B DOC_C", held="DOC_Y")
    after = solve(rules, "DOC_B DOC_C", held="DOC_X")
    assert list(when(before.plan)) == ["a_first", "c", "b_after_a"]
    assert list(when(after.plan)) == ["b_after_a", "y", "c"]
    assert compare_plans(before, after).order_changed


# Words


def test_the_words_never_promise_or_hide_time():
    result = solve(CHAIN, "DOC_B")
    first, second = result.plan.steps
    assert "comes immediately" in first.explanation and "one day" not in first.explanation
    assert second.explanation.startswith("Do this on the same day, once you have DOC_A.")
    assert "on the same day" in result.plan.summary and "0 days" not in result.plan.summary
    assert any("same day" in text and "not mean" in text for text in result.assumptions)
    later = solve(CHAIN, "DOC_D").plan.steps[-1]
    assert later.explanation.startswith("Start on day 2, once you have DOC_C.")


# The demonstrations


@pytest.mark.parametrize("name", RECORDED)
def test_the_demonstrations_answer_as_before(name: str):
    recorded = json.loads(RECORD_FILE.read_text(encoding="utf-8"))
    assert json.loads(json.dumps(answers(name, get_catalogue()))) == recorded[name]


# Do these tests test anything?


@pytest.mark.parametrize("name", [name for name in CIRCLES if "takes time" not in name])
def test_without_the_order_the_solver_accepts_circles(name: str, monkeypatch: pytest.MonkeyPatch):
    """The reason for the ranks."""
    monkeypatch.setattr(_Problem, "_add_order", lambda *_: None)
    rules = CIRCLES[name]
    selection = select_routes(rules, [], ["DOC_A"], FASTEST, time_limit_seconds=5)
    assert selection.report.status is SolverStatus.OPTIMAL
    assert not can_be_carried_out([r for r in rules if r.id in selection.route_ids], [])


TWO_WAYS_IN = [
    *CIRCLES["two items"],
    rule("a_direct", "DOC_A", days=9, fee=700),
    rule("b_direct", "DOC_B", days=8, fee=900),
]


def test_a_circle_with_two_costly_ways_in():
    """Every route is usable here, so only the ranks keep the solver out of the free circle."""
    fast, cheap = (solve(TWO_WAYS_IN, "DOC_A DOC_B", o).plan for o in (FASTEST, CHEAPEST))
    assert when(fast) == {"b_direct": (0, 1, 8), "a": (8, 1, 8)}
    assert when(cheap) == {"a_direct": (0, 1, 9), "b": (9, 1, 9)}


def test_a_plan_from_a_solver_without_order_is_never_shown(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(_Problem, "_add_order", lambda *_: None)
    result = solve(TWO_WAYS_IN, "DOC_A DOC_B")
    assert (result.outcome, result.plan) == (Outcome.FAILED, None)
    assert "wait for each other" in result.problems[0]


def test_time_alone_already_rules_out_circles_with_a_real_duration(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(_Problem, "_add_order", lambda *_: None)
    selection = select_routes(
        CIRCLES["one step takes time"], [], ["DOC_A"], FASTEST, time_limit_seconds=5
    )
    assert selection.report.status is SolverStatus.INFEASIBLE


def test_ranks_exist_only_inside_loops_of_immediate_routes():
    def ranked(rules, held: str = "") -> set[str]:
        return set(_Problem(rules, held.split(), ["DOC_A", "DOC_D"]).rank)

    assert ranked(CHAIN) == set()
    assert ranked(CIRCLES["one step takes time"]) == set()
    assert ranked(CIRCLES["three items"]) == {"DOC_A", "DOC_B", "DOC_C"}
    assert ranked([*CIRCLES["two items"], rule("d", "DOC_D", ["DOC_A"])]) == {"DOC_A", "DOC_B"}
    assert ranked(CIRCLES["three items"], held="DOC_B") == set()


@pytest.mark.parametrize("mutation", MUTATIONS, ids=lambda m: f"{Path(m.file).stem}: {m.what}")
def test_each_mutation_still_applies(mutation: Mutation):
    """`python -m tests.mutations` runs them. Here only: does each still change the code?"""
    source = (BACKEND_DIR / mutation.file).read_text(encoding="utf-8")
    assert source.count(mutation.old) == 1
