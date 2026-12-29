"""Short ways to build synthetic rules and cases. Nothing here describes a real procedure."""

import random
from collections.abc import Iterable, Mapping
from datetime import date
from itertools import combinations
from typing import Any

from app.engine.analysis import analyse
from app.engine.case import Case, Mode
from app.engine.results import Analysis
from app.rules.models import Dataset, Item, Rule, RuleSet

TODAY = date(2026, 1, 31)
SOURCE = {
    "url": "https://example.invalid/synthetic",
    "title": "Synthetic",
    "wording": "Synthetic",
    "checked_on": date(2026, 1, 1),
}
Group = str | tuple[int, str]


def make_rule(rule_id: str, obtains: str, requires: Iterable[Group] = (), **changes: Any) -> Rule:
    """Each group is "A B" for any one of them, or (2, "A B C") for at least two."""
    groups = [(1, group) if isinstance(group, str) else group for group in requires]
    data = {
        "id": rule_id,
        "title": f"Synthetic {rule_id}",
        "obtains": obtains,
        "jurisdiction": "national",
        "office": "Office A",
        "requires": [{"items": items.split(), "at_least": k} for k, items in groups],
        "sources": [SOURCE],
        "fee": {"paise": 0, "basis": "estimate"},
        "duration": {"days": 1, "basis": "estimate"},
        "visits": {"count": 1, "basis": "estimate"},
        "verified_by": "Test",
        "status": "verified",
    }
    return Rule.model_validate(data | changes)


def make_item(item_id: str) -> Item:
    if item_id.startswith("FACT_NUMBER"):
        return Item(id=item_id, name=item_id, kind="fact", answer="number")
    if item_id.startswith("FACT"):
        return Item(id=item_id, name=item_id, kind="fact", answer="yes_no")
    if item_id.startswith("EVIDENCE"):
        return Item(id=item_id, name=item_id, kind="evidence")
    if item_id.startswith("BENEFIT"):
        return Item(id=item_id, name=item_id, kind="benefit")
    form = "photocopy" if item_id.startswith("COPY") else "original"
    return Item(id=item_id, name=item_id, kind="document", form=form)


def make_rule_set(*rules: Rule, extra_items: Iterable[str] = ()) -> RuleSet:
    item_ids = set(extra_items)
    for rule in rules:
        item_ids.add(rule.obtains)
        item_ids |= {item for group in rule.requires for item in group.items}
        item_ids |= {condition.fact for condition in rule.eligibility}
    items = {item_id: make_item(item_id) for item_id in item_ids}
    return RuleSet(Dataset.SYNTHETIC, items, {rule.id: rule for rule in rules})


def run(
    rule_set: RuleSet,
    held: str = "",
    goals: str = "",
    facts: Mapping[str, bool | int] | None = None,
    refused: str = "",
    **case: Any,
) -> Analysis:
    return analyse(
        rule_set,
        Case(
            held=frozenset(held.split()),
            goals=frozenset(goals.split()),
            facts=facts or {},
            unavailable_rules=frozenset(refused.split()),
            **case,
        ),
        mode=Mode.DEMO,
        today=TODAY,
        max_age_days=90,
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


def timed_rule(
    rule_id: str,
    obtains: str,
    requires: Iterable[Group] = (),
    *,
    days: int = 0,
    fee: int = 0,
    visits: int = 0,
    **more: Any,
) -> Rule:
    """A route with known values. Without `days`, its result comes at once."""
    return make_rule(
        rule_id,
        obtains,
        requires,
        fee={"paise": fee, "basis": "official"},
        duration={"days": days, "immediate": days == 0, "basis": "official"},
        visits={"count": visits, "basis": "official"},
        **more,
    )
