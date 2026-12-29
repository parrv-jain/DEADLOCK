"""Applications under way: what is left of them counts, and nothing else follows from them."""

from dataclasses import astuple, replace

import pytest
from helpers import TODAY, make_rule_set, timed_rule

from app.engine.case import Case, CaseError, Mode, Ongoing
from app.engine.compare import NotificationKind, RemovalReason, compare_plans
from app.engine.eligibility import Exclusion
from app.engine.objectives import Objective, Totals, Weights
from app.engine.optimizer import SolverStatus, select_routes
from app.engine.plan_check import check_plan
from app.engine.plan_results import Bucket, Outcome, PlanResult, StepProgress
from app.engine.planner import PlanOptions, make_plan
from app.engine.progress import what_is_left, why_not_startable
from app.engine.results import BlockReason, ItemStatus, RouteStatus
from app.engine.schedule import without_unneeded
from app.rules.models import Rule

FASTEST, CHEAPEST, FEWEST = (Objective.FASTEST, Objective.CHEAPEST, Objective.FEWEST_VISITS)
CONTEXT = {"mode": Mode.DEMO, "today": TODAY, "max_age_days": 90}
rule = timed_rule


def make_case(goals: str, *in_progress: Ongoing, held: str = "", refused: str = "", **more) -> Case:
    return Case(
        held=frozenset(held.split()),
        goals=frozenset(goals.split()),
        unavailable_rules=frozenset(refused.split()),
        in_progress=in_progress,
        **more,
    )


def solve(rules, goals: str, *in_progress: Ongoing, objective=FASTEST, **more) -> PlanResult:
    options = more.pop("options", None)
    case = make_case(goals, *in_progress, **more)
    return make_plan(make_rule_set(*rules), case, objective, options=options, **CONTEXT)


def when(plan) -> dict[str, tuple[int, int, int]]:
    return {s.route: (s.start_day, s.order_in_day, s.finish_day) for s in plan.steps}


CHAIN = [
    rule("a", "DOC_A", days=10, fee=500, visits=2),
    rule("b", "DOC_B", ["DOC_A"], days=4, fee=100, visits=1),
]


# What is left


def test_only_the_rest_of_an_application_counts():
    before = solve(CHAIN, "DOC_B").plan
    assert before.totals == Totals(14, 600, 3)
    plan = solve(CHAIN, "DOC_B", Ongoing("a", days_left=3, fee_paid=True, visits_done=1)).plan
    assert when(plan) == {"a": (0, 1, 3), "b": (3, 1, 7)}
    assert plan.totals == Totals(7, 100, 2)
    assert plan.processing_days == 7
    first = plan.steps[0]
    assert (first.fee_paise, first.visits, first.duration_days) == (0, 1, 3)
    assert first.progress == StepProgress(3, True, 1)
    assert "elapsed_days" in plan.estimated


def test_an_unpaid_fee_still_counts_and_visits_never_go_below_zero():
    plan = solve(CHAIN, "DOC_B", Ongoing("a", days_left=3, visits_done=7)).plan
    assert plan.totals == Totals(7, 600, 1)


def test_an_unpaid_fee_range_stays_a_range():
    dear = rule("a", "DOC_A", days=1)
    fee = dear.fee.model_copy(update={"paise": 900, "lowest_paise": 100})
    dear = dear.model_copy(update={"fee": fee})
    assert solve([dear], "DOC_A", Ongoing("a", 1)).plan.steps[0].fee_lowest_paise == 100
    assert solve([dear], "DOC_A", Ongoing("a", 1, True)).plan.steps[0].fee_lowest_paise is None


def test_it_may_take_longer_than_the_rule_says():
    assert solve(CHAIN, "DOC_B", Ongoing("a", days_left=40)).plan.totals.elapsed_days == 44


# It is not a document


def test_what_is_under_way_satisfies_nothing_yet():
    result = solve(CHAIN, "DOC_B", Ongoing("a", days_left=3))
    items = {item.id: item for item in result.analysis.items}
    routes = {route.id: route for route in result.analysis.routes}
    assert items["DOC_A"].status is ItemStatus.IN_PROGRESS
    assert "do not have it yet" in items["DOC_A"].explanation
    assert items["DOC_B"].status is ItemStatus.RECOVERABLE_LATER
    assert "DOC_A" not in result.held
    assert (routes["a"].status, routes["b"].status) == (RouteStatus.IN_PROGRESS, RouteStatus.LATER)
    assert result.analysis.ready_routes == ()
    waiting, following = result.plan.steps
    assert (waiting.bucket, following.bucket) == (Bucket.IN_PROGRESS, Bucket.DO_NEXT)
    assert following.after == ("a",)


def test_a_result_expected_today_is_still_not_there():
    """0 days left is a forecast. What waits for it comes later the same day."""
    plan = solve(CHAIN, "DOC_B", Ongoing("a", days_left=0)).plan
    assert when(plan) == {"a": (0, 1, 0), "b": (0, 2, 4)}
    assert not plan.steps[0].is_immediate
    assert plan.steps[1].bucket is Bucket.DO_NEXT
    assert plan.open_ended == () and not plan.steps[1].dates_open


# Unknown time


def test_an_unknown_time_stays_unknown():
    result = solve(CHAIN, "DOC_B", Ongoing("a"))
    plan = result.plan
    assert plan.open_ended == ("a",)
    assert [step.dates_open for step in plan.steps] == [False, True]
    assert plan.steps[0].progress.days_left is None
    assert "Nobody can say" in plan.steps[0].explanation
    assert "not known" in plan.steps[1].explanation
    assert "at least 4 days" in plan.summary
    assert any("least it can take" in text for text in result.assumptions)


def test_open_dates_reach_every_later_step_but_no_other():
    rules = [*CHAIN, rule("c", "DOC_C", ["DOC_B"]), rule("d", "DOC_D", days=2)]
    plan = solve(rules, "DOC_C DOC_D", Ongoing("a")).plan
    open_dates = {step.route: step.dates_open for step in plan.steps}
    assert open_dates == {"a": False, "b": True, "c": True, "d": False}


def test_fastest_prefers_a_known_time_to_an_unknown_one():
    """Nobody can promise that waiting is faster, so it is not called the fastest."""
    rules = [
        rule("a", "DOC_A", days=1),
        rule("c", "DOC_C", days=30, fee=900),
        rule("b", "DOC_B", ["DOC_A DOC_C"]),
    ]
    fastest = solve(rules, "DOC_B", Ongoing("a"))
    assert set(when(fastest.plan)) == {"c", "b"}
    assert (fastest.plan.totals.elapsed_days, fastest.plan.open_ended) == (30, ())
    cheapest = solve(rules, "DOC_B", Ongoing("a"), objective=CHEAPEST).plan
    assert set(when(cheapest)) == {"a", "b"}
    assert Objective.FASTEST not in cheapest.best_for
    assert cheapest.solver.status is SolverStatus.OPTIMAL
    waiting = next(plan for plan in fastest.alternatives if plan.open_ended)
    assert "its end is not known" in waiting.trade_off
    assert "faster" not in waiting.trade_off


def test_balance_ignores_unknown_times_only_if_time_does_not_count():
    rules = [
        rule("a", "DOC_A", days=1),
        rule("c", "DOC_C", days=30, fee=900),
        rule("b", "DOC_B", ["DOC_A DOC_C"]),
    ]
    balanced = solve(rules, "DOC_B", Ongoing("a"), objective=Objective.BALANCED).plan
    assert balanced.open_ended == ()
    options = PlanOptions(weights=Weights(time=0, cost=1, visits=1))
    no_time = solve(
        rules, "DOC_B", Ongoing("a"), objective=Objective.BALANCED, options=options
    ).plan
    assert no_time.open_ended == ("a",)


def test_the_solver_reports_the_objective_and_not_the_unknown_times():
    left = what_is_left(CHAIN[0], Ongoing("a"))
    answer = select_routes(
        [left, CHAIN[1]], [], ["DOC_B"], FASTEST, time_limit_seconds=5, unknown_times=["a"]
    )
    assert (answer.report.status, answer.report.objective_value) == (SolverStatus.OPTIMAL, 4)


# Another way to the same document


OR = [
    rule("a_slow", "DOC_A", days=20, fee=100),
    rule("a_fast", "DOC_A", days=2, fee=900),
    rule("b", "DOC_B", ["DOC_A"], days=1),
]


@pytest.mark.parametrize("objective", Objective)
def test_no_second_application_for_the_same_document(objective: Objective):
    """Even if it would be faster. The person has to stop the first one, no plan does."""
    result = solve(OR, "DOC_B", Ongoing("a_slow", 19, True), objective=objective)
    assert set(when(result.plan)) == {"a_slow", "b"}
    routes = {route.id: route.status for route in result.analysis.routes}
    assert routes["a_fast"] is RouteStatus.OTHER_IN_PROGRESS


def test_a_refusal_opens_the_other_way():
    before = solve(OR, "DOC_B", Ongoing("a_slow", 19, True))
    after = solve(OR, "DOC_B", refused="a_slow")
    assert set(when(after.plan)) == {"a_fast", "b"}
    assert after.plan.totals == Totals(3, 900, 0)
    changes = compare_plans(before, after)
    assert [action.reason for action in changes.removed_actions] == [RemovalReason.REFUSED]


def test_an_application_that_no_goal_needs_is_left_out():
    rules = [*CHAIN, rule("x", "DOC_X", days=90, fee=9000, visits=9)]
    plan = solve(rules, "DOC_B", Ongoing("x", 80)).plan
    assert set(when(plan)) == {"a", "b"}
    assert plan.totals == Totals(14, 600, 3)


# No circles, no shortcuts


def test_an_application_under_way_is_never_part_of_a_circle():
    """A was applied for with evidence. The loop of A and B, both immediate, needs neither."""
    rules = [
        rule("a_from_b", "DOC_A", ["DOC_B"]),
        rule("b", "DOC_B", ["DOC_A"]),
        rule("a", "DOC_A", ["EVIDENCE_X"], days=5),
    ]
    plan = solve(rules, "DOC_B", Ongoing("a", 2), held="EVIDENCE_X").plan
    assert when(plan) == {"a": (0, 1, 2), "b": (2, 1, 2)}


def test_claiming_to_have_applied_does_not_open_a_deadlock():
    """What the application requires is not there, so nothing may rest on it."""
    rules = [rule("a", "DOC_A", ["DOC_B"]), rule("b", "DOC_B", ["DOC_A"])]
    result = solve(rules, "DOC_A", Ongoing("a", 1))
    assert (result.outcome, result.plan) == (Outcome.BLOCKED, None)
    routes = {route.id: route for route in result.analysis.routes}
    assert routes["a"].excluded_because is Exclusion.UNSUPPORTED_APPLICATION
    goal = result.analysis.goals[0]
    assert goal.reason is BlockReason.MISSING_PREREQUISITE
    assert "no plan can rely on it" in goal.explanation


def test_an_unsupported_application_is_not_started_again():
    """X can be obtained, but the plan must not send the person to the same office twice."""
    rules = [rule("x", "DOC_X"), rule("a", "DOC_A", ["DOC_X"], days=2), rule("a2", "DOC_A")]
    assert solve(rules[:2], "DOC_A", Ongoing("a", 1)).outcome is Outcome.BLOCKED
    assert set(when(solve(rules, "DOC_A", Ongoing("a", 1)).plan)) == {"a2"}


@pytest.mark.parametrize("change", [{"status": "draft", "verified_by": None}, {"eligibility": 1}])
def test_verification_and_eligibility_still_apply(change: dict):
    if "eligibility" in change:
        change = {"eligibility": [{"fact": "FACT_X", "equals": True}]}
    changed = Rule.model_validate(CHAIN[0].model_dump() | change)
    result = solve([changed, CHAIN[1]], "DOC_B", Ongoing("a", 1))
    assert (result.outcome, result.plan) == (Outcome.BLOCKED, None)


def test_a_document_that_turned_up_is_used_at_once():
    plan = solve(CHAIN, "DOC_B", Ongoing("a", 9), held="DOC_A").plan
    assert when(plan) == {"b": (0, 1, 4)}


@pytest.mark.parametrize(
    ("ongoing", "text"),
    [
        ([Ongoing("nope")], "unknown rule"),
        ([Ongoing("a_slow"), Ongoing("a_fast")], "only one application"),
        ([Ongoing("a_slow", -1)], "negative"),
        ([Ongoing("a_slow", visits_done=-1)], "negative"),
    ],
)
def test_contradictions_are_refused(ongoing: list[Ongoing], text: str):
    with pytest.raises(CaseError, match=text):
        solve(OR, "DOC_B", *ongoing)


def test_refused_and_in_progress_exclude_each_other():
    with pytest.raises(CaseError, match="was refused"):
        solve(OR, "DOC_B", Ongoing("a_slow"), refused="a_slow")


# Starting


@pytest.mark.parametrize(
    ("route", "case", "reason"),
    [
        ("a", {}, None),
        ("b", {}, "not there yet"),
        ("b", {"held": "DOC_A"}, None),
        ("a", {"held": "DOC_A"}, "already held"),
        ("a", {"refused": "a"}, "was refused"),
        ("draft", {}, "only a lead"),
        ("asks", {}, "not answered"),
        ("asks", {"facts": {"FACT_X": False}}, "does not apply"),
        ("asks", {"facts": {"FACT_X": True}}, None),
        ("other", {}, "same document"),
        ("second", {}, "already in progress"),
    ],
)
def test_what_can_be_started(route: str, case: dict, reason: str | None):
    draft = rule("draft", "DOC_D", status="draft", verified_by=None)
    asks = rule("asks", "DOC_E", eligibility=[{"fact": "FACT_X", "equals": True}])
    rule_set = make_rule_set(*CHAIN, draft, asks, rule("second", "DOC_S"), rule("other", "DOC_S"))
    answer = why_not_startable(
        rule_set.rules[route],
        make_case("DOC_B", Ongoing("second"), **case),
        rule_set,
        is_verified=route != "draft",
    )
    assert (answer is None) if reason is None else (reason in answer)


# The check that every plan has to pass


def checked(result: PlanResult, case: Case, rules=CHAIN, **changes) -> list[str]:
    return check_plan(replace(result.plan, **changes), make_rule_set(*rules), case, **CONTEXT)


def test_the_checker_notices_wrong_accounts_of_progress():
    ongoing = Ongoing("a", None, True, 1)
    result = solve(CHAIN, "DOC_B", ongoing)
    case = make_case("DOC_B", ongoing)
    first, second = result.plan.steps
    assert checked(result, case) == []

    def problems(steps, **changes) -> str:
        return " | ".join(checked(result, case, steps=tuple(steps), **changes))

    fee_again = replace(first, fee_paise=500)
    more = replace(result.plan.totals, cost_paise=600)
    assert "differ from the rule" in problems([fee_again, second], totals=more)
    visits_again = replace(first, visits=2)
    assert "differ from the rule" in problems([visits_again, second])
    known = replace(first, progress=StepProgress(0, True, 1))
    assert "differs from what was reported" in problems([known, second])
    hidden = replace(first, progress=None, bucket=Bucket.DO_NOW)
    assert "not in progress" in problems([hidden, second])
    assert "immediate" not in first.explanation
    assert "labels differ" in problems([replace(first, is_immediate=True), second])
    assert "do now or later" in problems([replace(first, bucket=Bucket.DO_NOW), second])
    assert "dates are open" in problems([first, replace(second, dates_open=False)])
    assert "unknown length" in problems([first, second], open_ended=())
    assert "do now or later" in problems([first, replace(second, bucket=Bucket.DO_NOW)])


def test_the_checker_refuses_a_second_application():
    """A plan made before the first one was handed in is no longer valid."""
    fresh = solve(OR, "DOC_B")
    assert set(when(fresh.plan)) == {"a_fast", "b"}
    problems = checked(fresh, make_case("DOC_B", Ongoing("a_slow", 5)), OR)
    assert "a_fast: another application for DOC_A is in progress" in problems
    assert any(
        "wrongly shown as not in progress" in problem
        for problem in checked(fresh, make_case("DOC_B", Ongoing("a_fast", 1)), OR)
    )


def test_the_checker_refuses_support_that_is_not_there():
    rules = [rule("a", "DOC_A", ["DOC_X"], days=2)]
    plan = solve(rules, "DOC_A", Ongoing("a", 1), held="DOC_X")
    problems = checked(plan, make_case("DOC_A", Ongoing("a", 1)), rules)
    assert "a: is in progress, but what it requires is not held" in problems


def test_waiting_for_an_unknown_time_is_dropped_if_a_known_way_is_there():
    rules = {
        "a": rule("a", "DOC_A", days=0),
        "b": rule("b", "DOC_B", ["DOC_A DOC_C"], days=5),
        "c": rule("c", "DOC_C", days=30),
    }
    assert set(without_unneeded(rules, (), {"DOC_B"})) == {"a", "b"}
    assert set(without_unneeded(rules, (), {"DOC_B"}, unknown_times={"a"})) == {"b", "c"}


def test_the_checker_refuses_waiting_that_only_seems_to_save_time():
    """With an unknown time, 0 days would look faster than the 30 days of the other way."""
    rules = [
        rule("a", "DOC_A", days=1),
        rule("c", "DOC_C", days=30),
        rule("b", "DOC_B", ["DOC_A DOC_C"]),
        rule("d", "DOC_D", ["DOC_C"], days=1),
    ]
    ongoing = Ongoing("a")
    plan = solve(rules, "DOC_B DOC_D", ongoing).plan
    assert set(when(plan)) == {"b", "c", "d"}
    assert plan.open_ended == ()


# Comparing


def test_handing_in_an_application_is_reported():
    before = solve(CHAIN, "DOC_B")
    after = solve(CHAIN, "DOC_B", Ongoing("a", 10, True))
    changes = compare_plans(before, after)
    assert changes.progress_changed == ("a",)
    assert changes.remaining_cost_paise.change == -500
    assert changes.moved_actions == () and changes.removed_actions == ()
    kinds = [notification.kind for notification in changes.notifications]
    assert kinds == [NotificationKind.PROGRESS, NotificationKind.ESTIMATE_CHANGED]
    unknown = compare_plans(before, solve(CHAIN, "DOC_B", Ongoing("a")))
    assert "at least 4 days" in unknown.notifications[-1].text


def test_same_input_gives_the_same_plan():
    ongoing = (Ongoing("a", 3), Ongoing("d", None, True))
    rules = [*CHAIN, rule("d", "DOC_D", days=2)]
    one = solve(rules, "DOC_B DOC_D", *ongoing)
    other = solve(rules[::-1], "DOC_B DOC_D", *ongoing[::-1])
    assert one == other
    assert astuple(one.plan.totals)[0] == 7
