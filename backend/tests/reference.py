"""A second, separate definition of "the best plan". It shares no code with the engine.

The optimiser orders steps with rank numbers, and the scheduler with rounds inside a day. This file
uses neither. It follows proofs instead: an item can be had if some chosen route delivers it and
everything handed over for that route can be had too, *without the item itself anywhere below*. The
last condition is what makes a circle impossible, whatever the durations are.

It tries every choice of routes, so it is only useful for small cases.
"""

from collections.abc import Collection, Iterable, Sequence
from fractions import Fraction
from itertools import chain, combinations, permutations, product

from helpers import allows

from app.rules.models import Rule

Totals = tuple[int, int, int]  # Days, paise, visits.


def hand_overs(rule: Rule) -> set[frozenset[str]]:
    """Every set of items that would satisfy the route."""
    picks = [combinations(group.items, group.at_least) for group in rule.requires]
    found = set()
    for choice in product(*picks):
        items = list(chain.from_iterable(choice))
        if not rule.one_item_per_group or len(items) == len(set(items)):
            found.add(frozenset(items))
    return found


def earliest(item: str, made_by: dict[str, Rule], held: Collection[str], below=()) -> int | None:
    """The first day the item can be had with these routes, or None if never."""
    if item in held:
        return 0
    if item in below or item not in made_by:
        return None
    rule = made_by[item]
    days = []
    for needed in hand_overs(rule):
        ready = [earliest(other, made_by, held, (*below, item)) for other in needed]
        if None not in ready:
            days.append(max(ready, default=0) + rule.duration.days)
    return min(days, default=None)


def possible_plans(rules: Iterable[Rule], held: Collection[str], goals: Collection[str]):
    """Every choice of at most one route per item that delivers all goals, with its totals."""
    options: dict[str, list[Rule | None]] = {}
    for rule in rules:
        if rule.obtains not in held:
            options.setdefault(rule.obtains, [None]).append(rule)
    for choice in product(*options.values()):
        made_by = {rule.obtains: rule for rule in choice if rule is not None}
        days = [earliest(goal, made_by, held) for goal in goals]
        if None not in days:
            chosen = made_by.values()
            yield (
                max(days, default=0),
                sum(rule.fee.paise for rule in chosen),
                sum(rule.visits.count for rule in chosen),
            )


def best_totals(
    rules: Sequence[Rule], held: Collection[str], goals: Collection[str]
) -> dict[str, Totals] | None:
    """The best totals for each objective, or None if the goals cannot be had."""
    found = set(possible_plans(rules, held, goals))
    if not found:
        return None
    best = {
        "fastest": min(found),
        "cheapest": min(found, key=lambda t: (t[1], t[0], t[2])),
        "fewest_visits": min(found, key=lambda t: (t[2], t[0], t[1])),
    }
    columns = list(zip(*best.values(), strict=True))

    def score(option: Totals) -> Fraction:
        return sum(
            Fraction(value - min(column), max(1, max(column) - min(column)))
            for value, column in zip(option, columns, strict=True)
        )

    return best | {"balanced": min(found, key=lambda option: (score(option), option))}


def can_be_carried_out(rules: Collection[Rule], held: Collection[str]) -> bool:
    """Whether some order exists in which each action finds what it needs. Tries every order."""
    for order in permutations(rules):
        available = set(held)
        for rule in order:
            if not allows(rule, frozenset(available)):
                break
            available.add(rule.obtains)
        else:
            return True
    return False


def follows_its_own_order(steps, rules: dict[str, Rule], held: Collection[str]) -> bool:
    """Someone doing the steps in the order shown always has what each step uses."""
    ready = dict.fromkeys(held, 0)
    for step in steps:
        rule = rules[step.route]
        for item in {item for use in step.uses for item in use.items}:
            if item not in ready or ready[item] > step.start_day:
                return False
        ready[rule.obtains] = step.start_day + rule.duration.days
    return True
