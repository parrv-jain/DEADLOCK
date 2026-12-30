"""Dates for a chosen set of routes. Every action starts as soon as what it needs is available.

Several actions can follow each other on one day, when a result comes at once. A place in the plan
is therefore a pair: the day, and the order within that day, which starts at 1 every day. Actions
with the same place are independent of each other.
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass

from app.engine.objectives import Totals
from app.engine.reachability import requirements_met
from app.rules.models import Rule, assign_distinct_items

Place = tuple[int, int]  # Day (0 is the first), and order within the day (1 comes first).


@dataclass(frozen=True)
class Schedule:
    starts: dict[str, Place]  # By route ID: where the action begins.
    ready: dict[str, Place]  # By item ID: the first place at which the item can be used.

    @property
    def elapsed_days(self) -> int:
        return max((day for day, _ in self.ready.values()), default=0)


def build_schedule(rules: Iterable[Rule], held: Collection[str]) -> Schedule | None:
    """None if some route could never start, for example because two wait for each other."""
    waiting = sorted(rules, key=lambda rule: rule.id)
    ready: dict[str, Place] = dict.fromkeys(sorted(held), (0, 1))
    starts: dict[str, Place] = {}
    now: Place = (0, 1)
    while waiting:
        available = {item for item, place in ready.items() if place <= now}
        for rule in [rule for rule in waiting if requirements_met(rule, available)]:
            starts[rule.id] = now
            day, order = now
            # What comes at once can be used next, but not by an action of the same place.
            place = (day + rule.duration.days, 1) if rule.duration.days else (day, order + 1)
            ready[rule.obtains] = min(place, ready.get(rule.obtains, place))
        waiting = [rule for rule in waiting if rule.id not in starts]
        later = [place for place in ready.values() if place > now]
        if waiting and not later:
            return None
        now = min(later, default=now)
    return Schedule(starts, ready)


def totals(rules: Collection[Rule], schedule: Schedule) -> Totals:
    return Totals(
        elapsed_days=schedule.elapsed_days,
        cost_paise=sum(rule.fee.paise for rule in rules),
        visits=sum(rule.visits.count for rule in rules),
    )


def items_used(rule: Rule, schedule: Schedule) -> tuple[tuple[str, ...], ...]:
    """What to hand over for each group: what is held first, then whatever arrived earliest."""
    start = schedule.starts[rule.id]
    ready = {item for item, place in schedule.ready.items() if place <= start}
    if rule.one_item_per_group:
        assigned = assign_distinct_items(rule.requires, ready)
        if assigned is None:
            raise ValueError(f"{rule.id} is scheduled before its requirements are available")
        return assigned

    def arrival(item: str) -> tuple[Place, str]:
        return schedule.ready[item], item

    return tuple(
        tuple(sorted((i for i in group.items if i in ready), key=arrival)[: group.at_least])
        for group in rule.requires
    )


def without_unneeded(
    rules: Mapping[str, Rule],
    held: Collection[str],
    goals: Collection[str],
    unknown_times: Collection[str] = (),
) -> dict[str, Rule]:
    """Drop actions that the goals do not need. Only matters when the solver ran out of time."""
    kept = dict(sorted(rules.items()))
    size = None
    while size != len(kept):  # Dropping one action can make an earlier one unneeded too.
        size = len(kept)
        for rule_id in list(kept):
            if not is_needed(rule_id, kept, held, goals, unknown_times):
                del kept[rule_id]
    return kept


def is_needed(
    rule_id: str,
    rules: Mapping[str, Rule],
    held: Collection[str],
    goals: Collection[str],
    unknown_times: Collection[str] = (),
) -> bool:
    """Whether leaving the action out would lose a goal or make the plan take longer.

    Waiting for an unknown time is worse than any number of days, so it never saves time.
    """
    everything = build_schedule(rules.values(), held)
    rest = build_schedule((rule for key, rule in rules.items() if key != rule_id), held)
    if everything is None or rest is None:
        return True
    if not set(goals) <= rest.ready.keys():
        return True
    return rule_id not in unknown_times and rest.elapsed_days > everything.elapsed_days
