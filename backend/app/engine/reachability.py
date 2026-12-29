"""What can be obtained, found by repeating "use every route that is ready" until nothing changes.

Each pass only looks at routes affected by newly obtained items, and an item is added at most once,
so this always ends, with or without dependency loops.
"""

from collections import defaultdict
from collections.abc import Collection, Container, Iterable
from dataclasses import dataclass

from app.rules.models import Rule, can_fill_with_distinct_items


@dataclass(frozen=True)
class Reachability:
    """Round 0 is what the person already has. Round 1 needs nothing else first, and so on."""

    item_rounds: dict[str, int]
    route_rounds: dict[str, int]


def requirements_met(rule: Rule, available: Container[str]) -> bool:
    """All groups (AND), each with at least k of its items (OR when k is 1)."""
    if rule.one_item_per_group:
        return can_fill_with_distinct_items(rule.requires, available)
    return all(
        sum(item in available for item in group.items) >= group.at_least for group in rule.requires
    )


def reach(rules: Iterable[Rule], held: Collection[str]) -> Reachability:
    ordered = sorted(rules, key=lambda rule: rule.id)
    used_by: dict[str, list[Rule]] = defaultdict(list)
    for rule in ordered:
        for item in {item for group in rule.requires for item in group.items}:
            used_by[item].append(rule)

    item_rounds = dict.fromkeys(sorted(held), 0)
    route_rounds: dict[str, int] = {}
    to_check = ordered
    current_round = 0
    while to_check:
        current_round += 1
        ready = [
            rule
            for rule in to_check
            if rule.id not in route_rounds and requirements_met(rule, item_rounds)
        ]
        route_rounds |= dict.fromkeys((rule.id for rule in ready), current_round)
        new_items = sorted({rule.obtains for rule in ready} - item_rounds.keys())
        item_rounds |= dict.fromkeys(new_items, current_round)
        affected = {rule.id: rule for item in new_items for rule in used_by[item]}
        to_check = [affected[rule_id] for rule_id in sorted(affected)]
    return Reachability(item_rounds, route_rounds)
