import ast
import random
import time
from dataclasses import replace
from datetime import date
from itertools import chain, combinations
from pathlib import Path

import pytest
from helpers import TODAY, make_rule, make_rule_set, run

import app.engine
from app.config import BACKEND_DIR
from app.demo import main as demo
from app.engine.analysis import analyse
from app.engine.case import Case, CaseError, Mode
from app.engine.deadlock import find_unlock_options
from app.engine.reachability import reach
from app.engine.results import Analysis, to_json_dict
from app.engine.view import graph_view
from app.rules.loader import load_rules
from app.rules.models import Dataset, Jurisdiction, Rule

LOOP = (make_rule("a", "DOC_A", ["DOC_B"]), make_rule("b", "DOC_B", ["DOC_A"]))


def item(analysis: Analysis, item_id: str):
    return next(result for result in analysis.items if result.id == item_id)


def route(analysis: Analysis, rule_id: str):
    return next(result for result in analysis.routes if result.id == rule_id)


# Reasons and loops beyond the shared scenarios


def test_deadlock_that_also_lacks_evidence_reports_both():
    analysis = run(make_rule_set(LOOP[0], make_rule("b", "DOC_B", ["DOC_A", "EVIDENCE_A"])))
    assert item(analysis, "DOC_A").reason == "circular"
    assert item(analysis, "DOC_A").root_causes == ("EVIDENCE_A",)
    assert "also held up by EVIDENCE_A" in item(analysis, "DOC_A").explanation


def test_loop_that_another_deadlock_holds_shut_is_not_a_deadlock_itself():
    # A-B would open if C were available, but C is stuck with D.
    rules = [*LOOP, make_rule("a_from_c", "DOC_A", ["DOC_C"])]
    rules += [make_rule("c", "DOC_C", ["DOC_D"]), make_rule("d", "DOC_D", ["DOC_C"])]
    analysis = run(make_rule_set(*rules))
    assert [d.items for d in analysis.deadlocks] == [("DOC_C", "DOC_D")]
    assert [(c.items[0], c.status) for c in analysis.cycles] == [
        ("DOC_A", "blocked"),
        ("DOC_C", "deadlock"),
    ]
    assert item(analysis, "DOC_B").deadlocks == ("deadlock-1",)


def test_deadlock_inside_a_larger_loop_shape():
    # All four are one loop shape, but A can come from evidence, so only C-D is stuck.
    rules = [
        make_rule("a", "DOC_A", ["DOC_B EVIDENCE_A"]),
        make_rule("b", "DOC_B", ["DOC_A", "DOC_C"]),
        make_rule("c", "DOC_C", ["DOC_D"]),
        make_rule("d", "DOC_D", ["DOC_C", "DOC_B DOC_A"]),
    ]
    analysis = run(make_rule_set(*rules), held="EVIDENCE_A")
    assert analysis.cycles[0].items == ("DOC_A", "DOC_B", "DOC_C", "DOC_D")
    assert [d.items for d in analysis.deadlocks] == [("DOC_C", "DOC_D")]
    assert analysis.recoverable == ("DOC_A",)


def test_loop_through_at_least_two_of_three():
    rules = [make_rule("a", "DOC_A", [(2, "DOC_B EVIDENCE_A EVIDENCE_B")]), LOOP[1]]
    assert run(make_rule_set(*rules), held="EVIDENCE_A").deadlocks == ()
    assert run(make_rule_set(*rules), held="EVIDENCE_A EVIDENCE_B").recoverable == (
        "DOC_A",
        "DOC_B",
    )


def test_deadlock_caused_by_needing_different_items():
    # EVIDENCE_A fits both groups but may fill only one, so DOC_B is still needed.
    rule = make_rule(
        "a", "DOC_A", ["EVIDENCE_A DOC_B", "EVIDENCE_A DOC_B"], one_item_per_group=True
    )
    analysis = run(make_rule_set(rule, LOOP[1]), held="EVIDENCE_A")
    assert [d.items for d in analysis.deadlocks] == [("DOC_A", "DOC_B")]
    assert route(analysis, "a").missing == ("DOC_B",)


@pytest.mark.parametrize(
    ("missing", "reason"),
    [
        ("DOC_X", "no_known_route"),
        ("BENEFIT_X", "no_known_route"),
        ("EVIDENCE_X", "missing_prerequisite"),
        ("COPY_X", "missing_prerequisite"),
    ],
)
def test_item_without_any_rule(missing: str, reason: str):
    analysis = run(make_rule_set(extra_items=[missing]), goals=missing)
    assert analysis.goals[0].reason == reason
    assert ("gap in our data" in analysis.goals[0].explanation) == (reason == "no_known_route")


def test_person_who_does_not_qualify():
    rule = make_rule("a", "DOC_A", eligibility=[{"fact": "FACT_A", "equals": True}])
    analysis = run(make_rule_set(rule), goals="DOC_A", facts={"FACT_A": False})
    assert analysis.goals[0].reason == "not_eligible"
    assert analysis.unanswered_facts == ()


def test_unknown_eligibility_blocks_a_way_out_but_is_mentioned():
    way_out = make_rule("a_way_out", "DOC_A", eligibility=[{"fact": "FACT_A", "equals": True}])
    rules = make_rule_set(*LOOP, way_out)
    analysis = run(rules)
    assert analysis.deadlocks[0].possible_escapes == ("a_way_out",)
    assert "Another route may open once you answer: FACT_A" in item(analysis, "DOC_A").explanation
    assert run(rules, facts={"FACT_A": True}).deadlocks == ()
    assert run(rules, facts={"FACT_A": False}).deadlocks[0].possible_escapes == ()


def test_lead_that_needs_the_loop_itself_is_no_escape():
    draft = make_rule("a_draft", "DOC_A", ["DOC_B"], status="draft")
    assert run(make_rule_set(*LOOP, draft)).deadlocks[0].possible_escapes == ()


def test_delhi_rules_do_not_apply_elsewhere():
    rules = make_rule_set(make_rule("a", "DOC_A", jurisdiction="delhi"), make_rule("b", "DOC_B"))
    assert run(rules).recoverable == ("DOC_A", "DOC_B")
    elsewhere = run(rules, jurisdiction=Jurisdiction.NATIONAL)
    assert elsewhere.recoverable == ("DOC_B",)
    assert route(elsewhere, "a").excluded_because == "other_jurisdiction"


def test_yes_no_fact_as_a_requirement_needs_a_confirmed_yes():
    rules = make_rule_set(make_rule("a", "DOC_A", ["FACT_A"]))
    assert run(rules).recoverable == ()
    assert run(rules).unanswered_facts == ("FACT_A",)
    assert run(rules, facts={"FACT_A": False}).recoverable == ()
    yes = run(rules, facts={"FACT_A": True})
    assert (yes.recoverable, yes.held) == (("DOC_A",), ())


def test_stale_rules_are_left_out():
    analysis = analyse(
        make_rule_set(make_rule("a", "DOC_A")),
        Case(goals=frozenset({"DOC_A"})),
        mode=Mode.DEMO,
        today=date(2026, 12, 1),
        max_age_days=90,
    )
    assert analysis.goals[0].reason == "no_verified_route"
    assert route(analysis, "a").rule_status == "stale"
    assert "None of the 1 rules is verified and current" in analysis.notices[1]


def test_choices_are_worded_as_choices():
    rules = make_rule_set(
        make_rule("a", "DOC_A"),
        make_rule("b", "DOC_B"),
        make_rule("c", "DOC_C"),
        make_rule("x", "DOC_X", ["DOC_A DOC_B"]),
        make_rule("y", "DOC_Y", [(2, "DOC_A DOC_B DOC_C"), "DOC_A"]),
    )
    analysis = run(rules)
    assert "after getting DOC_A or DOC_B." in item(analysis, "DOC_X").explanation
    assert (
        "after getting 2 of DOC_A, DOC_B and DOC_C and DOC_A."
        in item(analysis, "DOC_Y").explanation
    )


def test_empty_and_already_complete_cases():
    assert run(make_rule_set()).all_goals_achievable is None
    done = run(make_rule_set(make_rule("a", "DOC_A")), held="DOC_A", goals="DOC_A")
    assert (done.goals[0].status, done.all_goals_achievable) == ("held", True)
    assert (route(done, "a").status, done.ready_routes) == ("not_needed", ())


# Input checks


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ({"held": "DOC_Z"}, "held: unknown item DOC_Z"),
        ({"goals": "DOC_Z"}, "goals: unknown item DOC_Z"),
        ({"held": "FACT_A"}, "held: FACT_A is a fact"),
        ({"goals": "FACT_A"}, "goals: FACT_A is a fact"),
        ({"refused": "zzz"}, "unavailable_rules: unknown rule zzz"),
        ({"facts": {"DOC_A": True}}, "facts: DOC_A is not a known fact"),
        ({"facts": {"FACT_A": 1}}, "facts: FACT_A needs true or false"),
        ({"facts": {"FACT_NUMBER_A": True}}, "facts: FACT_NUMBER_A needs a whole number"),
        ({"facts": {"FACT_NUMBER_A": -1}}, "facts: FACT_NUMBER_A needs a whole number"),
    ],
)
def test_invalid_case(case: dict, message: str):
    rules = make_rule_set(make_rule("a", "DOC_A"), extra_items=["FACT_A", "FACT_NUMBER_A"])
    with pytest.raises(CaseError, match=message):
        run(rules, **case)


@pytest.mark.parametrize(
    ("dataset", "mode"), [(Dataset.SYNTHETIC, Mode.VERIFIED), (Dataset.OFFICIAL, Mode.DEMO)]
)
def test_modes_never_accept_the_other_dataset(dataset: Dataset, mode: Mode):
    rule_set = replace(make_rule_set(make_rule("a", "DOC_A")), dataset=dataset)
    with pytest.raises(CaseError, match=f"{mode} mode cannot use the {dataset} dataset"):
        analyse(rule_set, Case(), mode=mode, today=TODAY, max_age_days=90)


def test_real_drafts_never_produce_a_recovery():
    rule_set = load_rules(BACKEND_DIR.parent / "rules", date.today())
    drafts = {rule.id: rule for rule in rule_set.rules.values() if rule.status == "draft"}
    only_drafts = replace(rule_set, rules=drafts)
    goals = frozenset(rule.obtains for rule in drafts.values())
    facts = {i.id: True for i in rule_set.items.values() if i.answer == "yes_no"}
    analysis = analyse(
        only_drafts, Case(goals=goals, facts=facts), mode=Mode.VERIFIED, today=date.today(),
        max_age_days=90,
    )  # fmt: skip
    assert (analysis.recoverable, analysis.ready_routes) == ((), ())
    assert all(goal.status == "blocked" for goal in analysis.goals)
    if drafts:
        assert "no recovery can be guaranteed" in analysis.notices[0]


# Cross-checks against brute force, using definitions that share no code with the engine


def subsets(items):
    return map(
        frozenset, chain.from_iterable(combinations(items, n) for n in range(len(items) + 1))
    )


def allows(rule: Rule, available: frozenset[str]) -> bool:
    """Try every way of handing over items, instead of matching or counting shortcuts."""
    picks = [
        [set(pick) for pick in combinations(group.items, group.at_least) if available >= set(pick)]
        for group in rule.requires
    ]
    if not rule.one_item_per_group:
        return all(picks)

    def assign(index: int, used: set[str]) -> bool:
        if index == len(picks):
            return True
        return any(not pick & used and assign(index + 1, used | pick) for pick in picks[index])

    return assign(0, set())


def least_closed_set(rules: list[Rule], items: list[str], held: frozenset[str]) -> frozenset[str]:
    """The intersection of all sets that contain `held` and are closed under the rules."""
    closed = [
        chosen
        for chosen in subsets(items)
        if chosen >= held and all(r.obtains in chosen or not allows(r, chosen) for r in rules)
    ]
    return frozenset.intersection(*closed)


def random_problem(seed: int) -> tuple[list[Rule], list[str], frozenset[str]]:
    rng = random.Random(seed)
    items = [f"DOC_{letter}" for letter in "ABCDEF"[: rng.randint(3, 6)]]
    rules = []
    for number in range(rng.randint(2, 9)):
        target = rng.choice(items)
        others = [name for name in items if name != target]
        groups = []
        for _ in range(rng.choice([0, 1, 1, 1, 2, 2])):
            options = rng.sample(others, rng.randint(1, min(3, len(others))))
            groups.append((rng.randint(1, len(options)), " ".join(options)))
        distinct = rng.random() < 0.3
        try:
            rule = make_rule(f"r{number}", target, groups, one_item_per_group=distinct)
        except ValueError:  # Too few different items: not a valid rule.
            rule = make_rule(f"r{number}", target, groups)
        rules.append(rule)
    return rules, items, frozenset(rng.sample(items, rng.choice([0, 0, 1])))


@pytest.mark.parametrize("block", range(8))
def test_random_graphs_match_brute_force(block: int):
    for seed in range(block * 50, block * 50 + 50):
        rules, items, held = random_problem(seed)
        expected = least_closed_set(rules, items, held)
        assert reach(rules, held).item_rounds.keys() == expected, seed

        analysis = run(make_rule_set(*rules, extra_items=items), held=" ".join(held))
        blocked = frozenset(items) - expected
        assert set(analysis.unreachable) == blocked, seed

        # Blocked by loops alone: still blocked when every item with no route is supplied.
        dead_ends = blocked - {rule.obtains for rule in rules}
        circular = blocked - least_closed_set(rules, items, held | dead_ends)
        assert {i.id for i in analysis.items if i.reason == "circular"} == circular, seed
        assert bool(circular) == bool(analysis.deadlocks), seed

        # A deadlock stays shut even if everything outside it is available.
        for deadlock in analysis.deadlocks:
            members = frozenset(deadlock.items)
            assert members <= circular, seed
            outside = frozenset(items) - members
            assert least_closed_set(rules, items, outside) == outside, seed
        # And everything circular waits for at least one deadlock.
        assert all(item(analysis, name).deadlocks for name in circular), seed

        # Routes offered for an item must work without already having that item.
        for result in analysis.items:
            if result.round:
                others = [rule for rule in rules if rule.obtains != result.id]
                without = least_closed_set(others, items, held)
                own = {r.id for r in rules if r.obtains == result.id and allows(r, without)}
                assert set(result.routes) == own, seed


@pytest.mark.parametrize("block", range(4))
def test_unlock_options_match_brute_force(block: int):
    for seed in range(1000 + block * 25, 1025 + block * 25):
        rules, items, held = random_problem(seed)
        for target in sorted(frozenset(items) - least_closed_set(rules, items, held)):
            working = [
                extra
                for extra in subsets([name for name in items if name != target])
                if target in least_closed_set(rules, items, held | extra)
            ]
            smallest = min(map(len, working), default=0)
            expected = {extra for extra in working if len(extra) == smallest}
            options = find_unlock_options(target, rules, held)
            if smallest <= 3:
                assert {frozenset(option) for option in options.sets} == expected, (seed, target)


# Determinism and size


def big_rule_set(size: int):
    """A long chain, plus many small loops: some open, some shut."""
    rules = [make_rule("n0", "DOC_N0")]
    rules += [make_rule(f"n{i}", f"DOC_N{i}", [f"DOC_N{i - 1}"]) for i in range(1, size)]
    for i in range(size // 4):
        rules.append(make_rule(f"p{i}", f"DOC_P{i}", [f"DOC_Q{i}"]))
        rules.append(make_rule(f"q{i}", f"DOC_Q{i}", [f"DOC_P{i}"]))
        if i % 2:
            rules.append(make_rule(f"exit{i}", f"DOC_P{i}", [f"DOC_N{i}"]))
    return make_rule_set(*rules)


def test_same_result_whatever_the_input_order():
    rule_set = big_rule_set(24)
    goals = "DOC_N23 DOC_P0 DOC_P1"
    expected = run(rule_set, goals=goals)
    expected_view = graph_view(rule_set, expected)
    for seed in range(5):
        items, rules = list(rule_set.items.items()), list(rule_set.rules.items())
        random.Random(seed).shuffle(items)
        random.Random(seed).shuffle(rules)
        shuffled = replace(rule_set, items=dict(items), rules=dict(rules))
        assert run(shuffled, goals=goals) == expected
        assert graph_view(shuffled, expected) == expected_view


def test_large_graph_is_correct_and_fast():
    rule_set = big_rule_set(400)
    started = time.perf_counter()
    analysis = run(rule_set, goals="DOC_N399 DOC_P0 DOC_P1")
    graph_view(rule_set, analysis, whole_dataset=True)
    elapsed = time.perf_counter() - started
    assert item(analysis, "DOC_N399").round == 400
    assert (len(analysis.cycles), len(analysis.deadlocks)) == (100, 50)
    assert [goal.status for goal in analysis.goals] == ["achievable", "blocked", "achievable"]
    assert elapsed < 10


# Graph for display


def test_graph_keeps_and_or_logic():
    rules = make_rule_set(
        make_rule("x", "DOC_X", ["DOC_A DOC_B", (2, "DOC_A DOC_B EVIDENCE_A")]),
        make_rule("x_other", "DOC_X", eligibility=[{"fact": "FACT_NUMBER_A", "minimum": 18}]),
        make_rule("unrelated", "DOC_Z"),
    )
    analysis = run(rules, held="DOC_A", goals="DOC_X")
    view = graph_view(rules, analysis)
    nodes = {node.id: node for node in view.nodes}
    edges = {(edge.source, edge.target): str(edge.type) for edge in view.edges}

    assert (nodes["item:DOC_X"].logic, nodes["route:x"].logic) == ("any", "all")
    group = nodes["group:x:1"]
    assert (group.logic, group.at_least, group.status) == ("at_least", 2, "unmet")
    assert nodes["group:x:0"].status == "met"
    assert nodes["condition:x_other:0"].status == "unknown"
    assert nodes["condition:x_other:0"].label == "FACT_NUMBER_A: 18 or more"
    assert (nodes["goal:DOC_X"].status, nodes["route:x_other"].status) == ("blocked", "excluded")
    assert edges["item:DOC_A", "group:x:0"] == "option"
    assert edges["group:x:0", "route:x"] == "requires"
    assert edges["route:x", "item:DOC_X"] == "obtains"
    assert edges["condition:x_other:0", "route:x_other"] == "eligibility"
    assert edges["item:DOC_X", "goal:DOC_X"] == "goal"
    assert ("item:DOC_A", "item:DOC_X") not in edges

    assert "item:DOC_Z" not in nodes
    whole = graph_view(rules, analysis, whole_dataset=True)
    assert "item:DOC_Z" in {node.id for node in whole.nodes}


def test_graph_marks_the_deadlock_and_has_no_dangling_edges():
    rules = make_rule_set(*LOOP, make_rule("c", "DOC_C", ["DOC_A"]))
    view = graph_view(rules, run(rules, goals="DOC_C"))
    marked = {node.id for node in view.nodes if node.in_deadlock}
    assert marked == {"item:DOC_A", "item:DOC_B", "route:a", "route:b", "group:a:0", "group:b:0"}
    assert sum(edge.in_deadlock for edge in view.edges) == 6
    ids = [node.id for node in view.nodes]
    assert len(ids) == len(set(ids))
    assert all(edge.source in ids and edge.target in ids for edge in view.edges)


def test_results_become_plain_json():
    rules = make_rule_set(*LOOP)
    analysis = run(rules, goals="DOC_A")
    data = to_json_dict(analysis)
    assert (data["mode"], data["as_of"]) == ("demo", "2026-01-31")
    assert data["deadlocks"][0]["items"] == ["DOC_A", "DOC_B"]
    assert to_json_dict(graph_view(rules, analysis))["nodes"][0]["type"] == "goal"


# Architecture


def test_engine_is_independent_and_does_no_io():
    allowed = {"collections", "dataclasses", "datetime", "enum", "itertools", "typing"}
    allowed |= {"networkx", "pydantic", "app.engine", "app.rules.models"}
    for file in Path(app.engine.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            else:
                assert not (isinstance(node, ast.Name) and node.id in {"open", "print"}), file.name
                continue
            for module in modules:
                assert any(module == a or module.startswith(f"{a}.") for a in allowed), (
                    f"{file.name} imports {module}"
                )


# Demo command


def test_demo_reports_a_deadlock(capsys: pytest.CaptureFixture[str]):
    assert demo(["deadlock"]) == 0
    output = capsys.readouterr().out
    assert "Synthetic demonstration data" in output
    assert "DOC_A needs DOC_B and DOC_B needs DOC_A" in output
    assert "Result: not every goal can be reached yet" in output


def test_demo_options(capsys: pytest.CaptureFixture[str]):
    assert demo(["eligibility", "--fact", "FACT_NUMBER_A=17", "--json"]) == 0
    assert '"ready_routes": [\n      "a_child"' in capsys.readouterr().out
    assert demo(["--tour"]) == 0
    assert demo(["--official"]) == 0
    assert "Mode: verified (official dataset)" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["nothing"], "unknown scenario nothing"),
        (["chain", "--have", "DOC_Z"], "unknown item DOC_Z"),
        (["chain", "--official"], "not both"),
    ],
)
def test_demo_errors(arguments: list[str], message: str, capsys: pytest.CaptureFixture[str]):
    assert demo(arguments) == 1
    assert message in capsys.readouterr().err
