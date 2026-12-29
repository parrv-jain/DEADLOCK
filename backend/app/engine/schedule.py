"""Dates for a chosen set of routes. Every action starts as soon as what it needs is available."""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass

from app.engine.objectives import Totals
from app.engine.reachability import requirements_met
from app.rules.models import Rule, assign_distinct_items


@dataclass(frozen=True)
class Schedule:
    starts: dict[str, int]  # By route ID. Day 0 is the first day.
    finishes: dict[str, int]  # By item ID, 0 for what is held.

    @property
    def elapsed_days(self) -> int:
        return max(self.finishes.values(), default=0)


def build_schedule(rules: Iterable[Rule], held: Collection[str]) -> Schedule | None:
    """None if some route could never start, for example because two wait for each other."""
    waiting = sorted(rules, key=lambda rule: rule.id)
    finishes = dict.fromkeys(sorted(held), 0)
    starts: dict[str, int] = {}
    day = 0
    while waiting:
        available = {item for item, finish in finishes.items() if finish <= day}
        ready = [rule for rule in waiting if requirements_met(rule, available)]
        for rule in ready:
            starts[rule.id] = day
            finish = day + rule.duration.days
            finishes[rule.obtains] = min(finish, finishes.get(rule.obtains, finish))
        waiting = [rule for rule in waiting if rule.id not in starts]
        later = [finish for finish in finishes.values() if finish > day]
        if waiting and not later:
            return None
        day = min(later, default=day)
    return Schedule(starts, finishes)


def totals(rules: Collection[Rule], schedule: Schedule) -> Totals:
    return Totals(
        elapsed_days=schedule.elapsed_days,
        cost_paise=sum(rule.fee.paise for rule in rules),
        visits=sum(rule.visits.count for rule in rules),
    )


def items_used(rule: Rule, schedule: Schedule) -> tuple[tuple[str, ...], ...]:
    """What to hand over for each group: what is held first, then whatever arrived earliest."""
    start = schedule.starts[rule.id]
    ready = {item for item, finish in schedule.finishes.items() if finish <= start}
    if rule.one_item_per_group:
        assigned = assign_distinct_items(rule.requires, ready)
        if assigned is None:
            raise ValueError(f"{rule.id} is scheduled before its requirements are available")
        return assigned

    def arrival(item: str) -> tuple[int, str]:
        return schedule.finishes[item], item

    return tuple(
        tuple(sorted((i for i in group.items if i in ready), key=arrival)[: group.at_least])
        for group in rule.requires
    )


def without_unneeded(
    rules: Mapping[str, Rule], held: Collection[str], goals: Collection[str]
) -> dict[str, Rule]:
    """Drop actions that the goals do not need. Only matters when the solver ran out of time."""
    kept = dict(sorted(rules.items()))
    size = None
    while size != len(kept):  # Dropping one action can make an earlier one unneeded too.
        size = len(kept)
        for rule_id in list(kept):
            if not is_needed(rule_id, kept, held, goals):
                del kept[rule_id]
    return kept


def is_needed(
    rule_id: str, rules: Mapping[str, Rule], held: Collection[str], goals: Collection[str]
) -> bool:
    """Whether leaving the action out would lose a goal or make the plan take longer."""
    everything = build_schedule(rules.values(), held)
    rest = build_schedule((rule for key, rule in rules.items() if key != rule_id), held)
    if everything is None or rest is None:
        return True
    if not set(goals) <= rest.finishes.keys():
        return True
    return rest.elapsed_days > everything.elapsed_days
