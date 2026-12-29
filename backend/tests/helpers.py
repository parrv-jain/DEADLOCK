"""Short ways to build synthetic rules and cases. Nothing here describes a real procedure."""

from collections.abc import Iterable, Mapping
from datetime import date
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
