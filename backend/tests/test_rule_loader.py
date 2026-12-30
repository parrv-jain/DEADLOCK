from datetime import date
from pathlib import Path

import pytest

from app.rules.__main__ import main
from app.rules.loader import RuleLoadError, load_rules
from app.rules.models import Dataset, RuleSet, verified_rules

FIXTURES = Path(__file__).parent / "fixtures" / "rules"
TODAY = date(2026, 1, 31)
ITEMS = """dataset: synthetic
items:
  - {id: DOC_A, name: A, kind: document, form: original}
  - {id: DOC_B, name: B, kind: document, form: original}
  - {id: EVIDENCE_A, name: E, kind: evidence}
  - {id: FACT_YES_NO, name: F, kind: fact, answer: yes_no}
  - {id: FACT_NUMBER, name: N, kind: fact, answer: number}
  - {id: BENEFIT_A, name: R, kind: benefit}
"""


def rule_yaml(
    rule_id: str = "a",
    obtains: str = "DOC_A",
    requires: str = "[]",
    eligibility: str = "[]",
    host: str = "example.invalid",
    checked_on: str = "2026-01-01",
) -> str:
    return f"""  - id: {rule_id}
    title: Synthetic
    obtains: {obtains}
    jurisdiction: national
    office: Office A
    eligibility: {eligibility}
    requires: {requires}
    sources: [{{url: "https://{host}/x", title: T, wording: W, checked_on: {checked_on}}}]
    fee: {{paise: 0, basis: estimate}}
    duration: {{days: 1, basis: estimate}}
    visits: {{count: 0, basis: estimate}}
    verified_by: Test
    status: verified
"""


def load(folder: Path, **files: str) -> RuleSet:
    for name, text in files.items():
        (folder / f"{name}.yaml").write_text(text, encoding="utf-8")
    return load_rules(folder, TODAY)


def problems(folder: Path, **files: str) -> list[str]:
    with pytest.raises(RuleLoadError) as error:
        load(folder, **files)
    return [str(problem) for problem in error.value.problems]


# Synthetic scenarios


@pytest.mark.parametrize("file", sorted(FIXTURES.glob("*.yaml")), ids=lambda file: file.stem)
def test_scenario_is_valid_labelled_and_clearly_synthetic(file: Path):
    rule_set = load_rules(file, TODAY)
    assert rule_set.dataset is Dataset.SYNTHETIC
    assert "Synthetic test data, not a real rule" in file.read_text(encoding="utf-8")
    assert all(item.id == item.name for item in rule_set.items.values())
    assert all(rule.title.startswith("Synthetic") for rule in rule_set.rules.values())


def test_every_scenario_is_documented():
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert [f.stem for f in FIXTURES.glob("*.yaml") if f"`{f.stem}`" not in readme] == []


def test_circular_requirements_are_valid_input():
    rules = load_rules(FIXTURES / "deadlock.yaml", TODAY).rules
    assert rules["a"].requires[0].items == ("DOC_B",)
    assert rules["b"].requires[0].items == ("DOC_A",)


def test_alternative_routes_share_a_target():
    rules = load_rules(FIXTURES / "alternative_routes.yaml", TODAY).rules
    assert [rule.obtains for rule in rules.values()] == ["DOC_C", "DOC_C"]


def test_only_verified_and_current_rules_can_be_planned_with():
    chain = load_rules(FIXTURES / "chain.yaml", TODAY)
    draft = load_rules(FIXTURES / "draft_only.yaml", TODAY)
    assert list(verified_rules(chain, TODAY, 90)) == ["a", "b", "c"]
    assert verified_rules(chain, TODAY, 29) == {}
    assert verified_rules(draft, TODAY, 90) == {}


# Loading


def test_folder_and_subfolders_are_loaded_together(tmp_path: Path):
    (tmp_path / "more").mkdir()
    (tmp_path / "more" / "rules.YML").write_text(
        "dataset: synthetic\nrules:\n" + rule_yaml(), encoding="utf-8"
    )
    rule_set = load(tmp_path, items=ITEMS)
    assert (len(rule_set.items), list(rule_set.rules)) == (6, ["a"])


def test_missing_path_and_empty_folder(tmp_path: Path):
    with pytest.raises(RuleLoadError, match="not found"):
        load_rules(tmp_path / "nowhere", TODAY)
    with pytest.raises(RuleLoadError, match="no .yaml files found"):
        load_rules(tmp_path, TODAY)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", "x.yaml: the file is empty"),
        ("- a", "x.yaml: expected dataset, items, rules at the top level"),
        ("dataset: synthetic\nitems: {}", "x.yaml: items: expected a list"),
        (
            "dataset: synthetic\nitem: []",
            "x.yaml: item: unknown section; use dataset, items, rules",
        ),
        ("items: []", "x.yaml: dataset: must be one of: official, synthetic"),
        ("dataset: [official]", "x.yaml: dataset: must be one of: official, synthetic"),
        ("dataset: synthetic\nitems: [", "x.yaml: line 2: not valid YAML"),
        ("dataset: synthetic\nx: !!python/name:os.system", "x.yaml: line 2: not valid YAML"),
        ("dataset: synthetic\nx: 2026-02-30", "x.yaml: not valid YAML: day"),
        ("dataset: synthetic\ndataset: official", "'dataset' appears twice"),
    ],
)
def test_malformed_files(tmp_path: Path, text: str, expected: str):
    assert any(expected in problem for problem in problems(tmp_path, x=text))


def test_repeated_key_inside_a_rule_is_rejected(tmp_path: Path):
    text = ITEMS + "rules:\n" + rule_yaml() + "    requires: [{items: [DOC_B]}]\n"
    assert problems(tmp_path, x=text) == [
        "x.yaml: line 23: not valid YAML: 'requires' appears twice"
    ]


def test_file_that_is_not_utf8(tmp_path: Path):
    (tmp_path / "x.yaml").write_bytes(b"dataset: synthetic # \xff")
    with pytest.raises(RuleLoadError, match="not valid YAML"):
        load_rules(tmp_path, TODAY)


# Checks between entries


def test_duplicate_ids_name_both_places(tmp_path: Path):
    second = "dataset: synthetic\nitems:\n  - {id: DOC_A, name: A, kind: evidence}\nrules:\n"
    found = problems(
        tmp_path, one=ITEMS + "rules:\n" + rule_yaml(), two=second + rule_yaml(obtains="DOC_B")
    )
    assert found == [
        "two.yaml: items[0] (DOC_A).id: already defined in one.yaml items[0] (DOC_A)",
        "two.yaml: rules[0] (a).id: already defined in one.yaml rules[0] (a)",
    ]


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"obtains": "DOC_Z"}, "obtains: unknown item DOC_Z; did you mean DOC_"),
        ({"obtains": "FACT_YES_NO"}, "obtains: a fact cannot be obtained by a route"),
        ({"requires": "[{items: [XYZ]}]"}, "requires[0].items[0]: unknown item XYZ"),
        (
            {"requires": "[{items: [DOC_B]}, {items: [DOC_B, EVIDENCE_B]}]"},
            "requires[1].items[1]: unknown item EVIDENCE_B; did you mean EVIDENCE_A?",
        ),
        (
            {"requires": "[{items: [FACT_NUMBER]}]"},
            "requires[0].items[0]: FACT_NUMBER is a number; test it under 'eligibility'",
        ),
        (
            {"requires": "[{items: [BENEFIT_A]}]"},
            "requires[0].items[0]: BENEFIT_A is a benefit, which cannot be used as evidence",
        ),
        (
            {"eligibility": "[{fact: FACT_X, equals: true}]"},
            "eligibility[0].fact: unknown item FACT_X",
        ),
        (
            {"eligibility": "[{fact: DOC_B, equals: true}]"},
            "eligibility[0].fact: DOC_B is not a fact; put it under 'requires'",
        ),
        (
            {"eligibility": "[{fact: FACT_YES_NO, minimum: 1}]"},
            "eligibility[0]: FACT_YES_NO is a yes_no fact, so use equals",
        ),
        (
            {"eligibility": "[{fact: FACT_NUMBER, equals: true}]"},
            "eligibility[0]: FACT_NUMBER is a number fact, so use minimum or maximum",
        ),
        ({"checked_on": "2026-02-01"}, "sources[0].checked_on: 2026-02-01 is in the future"),
        (
            {"host": "uidai.example.com"},
            "sources[0].url: synthetic rules must use a .invalid address",
        ),
    ],
)
def test_invalid_references(tmp_path: Path, changes: dict[str, str], expected: str):
    found = problems(tmp_path, x=ITEMS + "rules:\n" + rule_yaml(**changes))
    assert len(found) == 1
    assert found[0].startswith(f"x.yaml: rules[0] (a).{expected}")


def test_valid_use_of_every_item_kind(tmp_path: Path):
    text = rule_yaml(
        obtains="BENEFIT_A",
        requires="[{items: [DOC_A, EVIDENCE_A]}, {items: [FACT_YES_NO]}]",
        eligibility="[{fact: FACT_YES_NO, equals: false}, {fact: FACT_NUMBER, minimum: 18}]",
    )
    assert load(tmp_path, x=ITEMS + "rules:\n" + text).rules["a"].obtains == "BENEFIT_A"


def test_all_problems_are_reported_without_side_effects(tmp_path: Path):
    text = ITEMS.replace("name: B, kind: document", "name: B, kind: documnt") + "rules:\n"
    text += rule_yaml(requires="[{items: [DOC_B]}]") + rule_yaml("b", obtains="DOC_Q")
    found = problems(tmp_path, x=text)
    # DOC_B has its own error, so rule `a` is not also accused of using an unknown item.
    assert [problem.split(": ")[1] for problem in found] == [
        "items[1] (DOC_B).kind",
        "rules[1] (b).obtains",
    ]


def test_unreadable_file_does_not_hide_behind_unknown_items(tmp_path: Path):
    found = problems(tmp_path, items="items: [", rules="dataset: synthetic\nrules:\n" + rule_yaml())
    assert len(found) == 1 and found[0].startswith("items.yaml: line 1")


# Separation of real and synthetic rules


def test_datasets_cannot_be_mixed(tmp_path: Path):
    found = problems(tmp_path, one=ITEMS, two="dataset: official\nitems: []")
    assert found == ["two.yaml: dataset: official cannot be mixed with synthetic (one.yaml)"]


def test_official_rules_cannot_use_a_placeholder_source(tmp_path: Path):
    text = ITEMS.replace("synthetic", "official") + "rules:\n" + draft_yaml()
    assert problems(tmp_path, x=text) == [
        "x.yaml: rules[0] (a).sources[0].url: official rules need a real address"
    ]


# Evidence


def draft_yaml(**fields: str) -> str:
    return (
        rule_yaml(**fields)
        .replace("status: verified", "status: draft")
        .replace("    verified_by: Test\n", "")
    )


def test_an_official_rule_cannot_be_verified_without_its_evidence(tmp_path: Path):
    text = ITEMS.replace("synthetic", "official") + "rules:\n" + rule_yaml(host="example.org")
    found = problems(tmp_path, x=text)
    assert len(found) == 6
    assert all(".status: cannot be verified: " in problem for problem in found)
    assert any("no source supports: result, requires" in problem for problem in found)


def test_a_page_cannot_have_been_read_in_the_future(tmp_path: Path):
    text = draft_yaml().replace("checked_on: 2026-01-01", "accessed_on: 2026-02-01")
    assert problems(tmp_path, x=ITEMS + "rules:\n" + text) == [
        "x.yaml: rules[0] (a).sources[0].accessed_on: 2026-02-01 is in the future"
    ]


def test_rejected_rules_are_kept_apart(tmp_path: Path):
    ruled_out = draft_yaml().replace("draft", "rejected\n    status_reason: Not a route")
    rule_set = load(tmp_path, x=ITEMS + "rules:\n" + ruled_out + draft_yaml(rule_id="b"))
    assert (list(rule_set.rules), list(rule_set.rejected)) == (["b"], ["a"])
    assert verified_rules(rule_set, TODAY, 90) == {}


# Command line


def test_command_reports_success_and_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setattr("sys.argv", ["app.rules", str(FIXTURES / "draft_only.yaml")])
    assert main() == 0
    assert "OK, synthetic dataset: 1 items, 1 rules (1 draft)" in capsys.readouterr().out

    monkeypatch.setattr("sys.argv", ["app.rules", str(tmp_path)])
    assert main() == 1
    assert "1 problem(s) found" in capsys.readouterr().out
