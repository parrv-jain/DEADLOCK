"""Every synthetic scenario, checked against the table in fixtures/rules/README.md."""

from pathlib import Path

import pytest
from helpers import TODAY, run

from app.engine.results import Analysis
from app.rules.loader import load_rules

FIXTURES = Path(__file__).parent / "fixtures" / "rules"


def scenario(name: str, **case) -> Analysis:
    rule_set = load_rules(FIXTURES / f"{name}.yaml", TODAY)
    documents = [item for item in rule_set.items if item.startswith("DOC")]
    goals = " ".join(item for item in documents if item not in case.get("held", "").split())
    return run(rule_set, goals=goals, **case)


def steps(analysis: Analysis) -> dict[str, int]:
    return {item.id: item.round for item in analysis.items if item.round}


def reasons(analysis: Analysis) -> dict[str, str]:
    return {goal.item: str(goal.reason) for goal in analysis.goals if goal.reason}


def unlocks(analysis: Analysis, goal: str) -> set[frozenset[str]]:
    options = next(result.unlock_options for result in analysis.goals if result.item == goal)
    assert options is not None and options.complete
    return {frozenset(option) for option in options.sets}


def sets(*options: str) -> set[frozenset[str]]:
    return {frozenset(option.split()) for option in options}


@pytest.mark.parametrize(
    ("name", "case", "expected"),
    [
        ("chain", {}, {"DOC_A": 1, "DOC_B": 2, "DOC_C": 3}),
        ("chain", {"held": "DOC_B"}, {"DOC_A": 1, "DOC_C": 1}),
        (
            "multiple_prerequisites",
            {"held": "EVIDENCE_A"},
            {"DOC_A": 1, "DOC_B": 1, "DOC_C": 2},
        ),
        ("shared_prerequisite", {}, {"DOC_A": 1, "DOC_B": 2, "DOC_C": 2, "DOC_D": 3}),
        ("alternative_routes", {"held": "DOC_A DOC_B"}, {"DOC_C": 1}),
        ("alternative_routes", {"held": "DOC_B"}, {"DOC_C": 1}),
        ("k_of_n", {"held": "EVIDENCE_A EVIDENCE_C"}, {"DOC_A": 1}),
        ("k_of_n", {"held": "EVIDENCE_A"}, {}),
        ("one_document_many_groups", {"held": "DOC_A"}, {"DOC_B": 1}),
        ("one_item_per_group", {"held": "EVIDENCE_A"}, {}),
        ("one_item_per_group", {"held": "EVIDENCE_A EVIDENCE_B"}, {"DOC_A": 1}),
        ("deadlock", {"held": "DOC_A"}, {"DOC_B": 1}),
        ("cycle_with_exit", {"held": "EVIDENCE_A"}, {"DOC_A": 1, "DOC_B": 2}),
        ("nested_cycles", {"held": "DOC_B"}, {"DOC_A": 1, "DOC_C": 1, "DOC_D": 2}),
        ("refusal_with_alternative", {}, {"DOC_A": 1, "DOC_B": 1, "DOC_C": 2}),
    ],
)
def test_what_is_recoverable_and_in_which_step(name: str, case: dict, expected: dict[str, int]):
    assert steps(scenario(name, **case)) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("deadlock", {"DOC_A": "circular", "DOC_B": "circular"}),
        ("nested_cycles", dict.fromkeys(["DOC_A", "DOC_B", "DOC_C", "DOC_D"], "circular")),
        ("two_deadlocks", dict.fromkeys(["DOC_A", "DOC_B", "DOC_C", "DOC_D", "DOC_E"], "circular")),
        ("cycle_with_exit", dict.fromkeys(["DOC_A", "DOC_B"], "missing_prerequisite")),
        ("missing_prerequisite", {"DOC_A": "missing_prerequisite"}),
        ("multiple_prerequisites", {"DOC_C": "missing_prerequisite"}),
        ("draft_only", {"DOC_A": "no_verified_route"}),
        ("eligibility", {"DOC_A": "eligibility_unknown"}),
    ],
)
def test_why_a_goal_is_blocked(name: str, expected: dict[str, str]):
    assert reasons(scenario(name)) == expected


def test_loop_without_a_way_out_is_a_deadlock():
    analysis = scenario("deadlock")
    assert [(c.items, c.status) for c in analysis.cycles] == [(("DOC_A", "DOC_B"), "deadlock")]
    assert [d.items for d in analysis.deadlocks] == [("DOC_A", "DOC_B")]
    assert (analysis.ready_routes, analysis.all_goals_achievable) == ((), False)


def test_loop_with_a_way_out_is_not_a_deadlock():
    analysis = scenario("cycle_with_exit", held="EVIDENCE_A")
    (cycle,) = analysis.cycles
    assert (cycle.status, cycle.escape_routes) == ("escaped", ("a_from_evidence",))
    assert (analysis.deadlocks, analysis.all_goals_achievable) == ((), True)


def test_loop_whose_way_out_is_missing_is_not_a_deadlock_either():
    analysis = scenario("cycle_with_exit")
    assert [cycle.status for cycle in analysis.cycles] == ["blocked"]
    assert analysis.deadlocks == ()
    assert unlocks(analysis, "DOC_A") == sets("DOC_B", "EVIDENCE_A")


def test_route_that_needs_its_own_result_is_not_an_alternative():
    # Regression: DOC_A gives DOC_B, which then "allows" the route from DOC_B back to DOC_A.
    analysis = scenario("cycle_with_exit", held="EVIDENCE_A")
    assert analysis.items[0].routes == ("a_from_evidence",)
    assert {r.id: str(r.status) for r in analysis.routes}["a_from_b"] == "needs_own_result"


def test_held_document_opens_the_loop():
    (cycle,) = scenario("deadlock", held="DOC_A").cycles
    assert (cycle.status, cycle.held_members, cycle.escape_routes) == ("escaped", ("DOC_A",), ())


def test_separate_deadlocks_are_reported_separately():
    analysis = scenario("two_deadlocks")
    assert [d.items for d in analysis.deadlocks] == [("DOC_A", "DOC_B"), ("DOC_C", "DOC_D")]
    waiting = {item.id: item.deadlocks for item in analysis.items}
    assert waiting["DOC_E"] == ("deadlock-1",)
    assert waiting["DOC_F"] == ()
    assert analysis.recoverable == ("DOC_F",)


def test_nested_loops_form_one_deadlock_that_excludes_what_only_waits_for_it():
    analysis = scenario("nested_cycles")
    assert [d.items for d in analysis.deadlocks] == [("DOC_A", "DOC_B", "DOC_C")]
    assert unlocks(analysis, "DOC_D") == sets("DOC_B")


def test_unverified_way_out_is_shown_but_never_used():
    analysis = scenario("deadlock_with_unverified_exit")
    (deadlock,) = analysis.deadlocks
    assert deadlock.possible_escapes == ("a_unverified",)
    assert analysis.recoverable == ()
    draft = next(route for route in analysis.routes if route.id == "a_unverified")
    assert (draft.status, draft.excluded_because) == ("excluded", "unverified")


def test_unlock_options_are_the_smallest_sets():
    assert unlocks(scenario("several_minimum_sets"), "DOC_A") == sets("EVIDENCE_A", "EVIDENCE_B")
    assert unlocks(scenario("one_item_per_group"), "DOC_A") == sets("EVIDENCE_A EVIDENCE_B")
    assert unlocks(scenario("k_of_n"), "DOC_A") == sets(
        "EVIDENCE_A EVIDENCE_B", "EVIDENCE_A EVIDENCE_C", "EVIDENCE_B EVIDENCE_C"
    )


@pytest.mark.parametrize(
    ("facts", "ready", "reason"),
    [
        ({}, (), "eligibility_unknown"),
        ({"FACT_NUMBER_A": 17}, ("a_child",), None),
        ({"FACT_NUMBER_A": 18}, (), "eligibility_unknown"),
        ({"FACT_NUMBER_A": 18, "FACT_YES_NO_A": False}, ("a_adult_first_time",), None),
        ({"FACT_NUMBER_A": 18, "FACT_YES_NO_A": True}, ("a_known_before",), None),
        ({"FACT_YES_NO_A": False}, (), "eligibility_unknown"),
    ],
)
def test_eligibility_is_never_assumed(facts: dict, ready: tuple[str, ...], reason: str | None):
    analysis = scenario("eligibility", facts=facts)
    assert analysis.ready_routes == ready
    assert analysis.goals[0].reason == reason
    if reason:
        assert set(analysis.unanswered_facts) == {"FACT_NUMBER_A", "FACT_YES_NO_A"} - facts.keys()


def test_refusal_moves_to_the_alternative_then_blocks():
    def routes_to_c(refused: str) -> tuple[str, ...]:
        return scenario("refusal_with_alternative", refused=refused).goals[2].routes

    assert routes_to_c("") == ("c_fast", "c_slow")
    assert routes_to_c("c_fast") == ("c_slow",)
    assert reasons(scenario("refusal_with_alternative", refused="c_fast c_slow")) == {
        "DOC_C": "route_refused"
    }
