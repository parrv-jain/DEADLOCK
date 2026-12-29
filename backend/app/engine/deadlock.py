"""Dependency loops, and which of them really stop recovery.

A loop in the graph is only a shape. It is a deadlock when its members stay out of reach even if
everything outside the loop were available. That is decided by reachability, not by the shape.
"""

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from itertools import combinations

import networkx as nx

from app.engine.graph import NodeType, build_graph
from app.engine.reachability import reach, requirements_met
from app.rules.models import Item, Rule

MAX_UNLOCK_SIZE = 3
MAX_UNLOCK_CHECKS = 2000


@dataclass(frozen=True)
class Loop:
    items: tuple[str, ...]
    routes: tuple[str, ...]
    # A shortest loop through each of `items`. Each entry needs the next; the last needs the first.
    examples: tuple[tuple[str, ...], ...]

    def example_for(self, item_id: str) -> tuple[str, ...]:
        """The loop to show for an item, or the first loop if the item only depends on it."""
        return self.examples[self.items.index(item_id) if item_id in self.items else 0]


@dataclass(frozen=True)
class UnlockOptions:
    """Smallest sets of items that would make a target reachable if the person had them."""

    sets: tuple[tuple[str, ...], ...]
    complete: bool  # False if the search limit was hit, so there may be other options.


def missing_items(rule: Rule, available: Collection[str]) -> tuple[str, ...]:
    """Unavailable items that could help fill a group that is still short."""
    if requirements_met(rule, available):
        return ()
    short = [
        group
        for group in rule.requires
        if sum(item in available for item in group.items) < group.at_least
    ]
    # Every group is full on its own, but the office wants a different item for each.
    groups = short or rule.requires
    return tuple(sorted({i for group in groups for i in group.items if i not in available}))


def find_loops(items: Iterable[Item], rules: Collection[Rule]) -> list[Loop]:
    """Every group of items that depend on each other, whether or not it causes a problem."""
    graph = build_graph(items, rules)
    loops = []
    for component in nx.strongly_connected_components(graph):
        members = [graph.nodes[node] for node in component]
        item_ids = {node["item"] for node in members if node["type"] is NodeType.ITEM}
        routes = {node["rule"] for node in members if node["type"] is NodeType.ROUTE}
        if len(item_ids) > 1:
            loops.append(_loop(item_ids, routes, _links(rules, item_ids)))
    return sorted(loops, key=lambda loop: loop.items)


def find_deadlocks(
    rules: Collection[Rule], stuck: Collection[str], all_items: Collection[str]
) -> list[Loop]:
    """Loops among `stuck` whose members cannot be reached even with everything else available."""
    everything = frozenset(all_items)
    found = []
    to_check = [frozenset(stuck)]
    while to_check:
        candidate = to_check.pop()
        reachable = reach(rules, everything - candidate).item_rounds
        still_stuck = candidate - reachable.keys()
        needs = _needs(rules, still_stuck, reachable)
        for component in nx.strongly_connected_components(needs):
            if len(component) < 2:
                continue
            if component == still_stuck:
                routes = {
                    rule.id
                    for rule in rules
                    if rule.obtains in component
                    and component.intersection(missing_items(rule, reachable))
                }
                found.append(_loop(component, routes, needs))
            else:
                to_check.append(frozenset(component))
    return sorted(found, key=lambda loop: loop.items)


def find_unlock_options(
    target: str, rules: Collection[Rule], held: Collection[str]
) -> UnlockOptions:
    """Try every set of one item, then two, then three. Never suggests the target itself."""
    available = reach(rules, held).item_rounds
    routes_to: dict[str, list[Rule]] = defaultdict(list)
    for rule in rules:
        routes_to[rule.obtains].append(rule)

    relevant = {target}
    to_visit = [target]
    while to_visit:
        for rule in routes_to[to_visit.pop()]:
            new = set(missing_items(rule, available)) - relevant
            relevant |= new
            to_visit += new
    relevant_rules = [rule for item in sorted(relevant) for rule in routes_to[item]]
    candidates = sorted(relevant - {target})

    checks = 0
    for size in range(1, min(MAX_UNLOCK_SIZE, len(candidates)) + 1):
        found = []
        for option in combinations(candidates, size):
            checks += 1
            if checks > MAX_UNLOCK_CHECKS:
                return UnlockOptions(tuple(found), complete=False)
            if target in reach(relevant_rules, available.keys() | set(option)).item_rounds:
                found.append(option)
        if found:
            return UnlockOptions(tuple(found), complete=True)
    return UnlockOptions((), complete=len(candidates) <= MAX_UNLOCK_SIZE)


def _needs(
    rules: Iterable[Rule], members: Collection[str], available: Collection[str]
) -> nx.DiGraph:
    """Edges from each member to the other members it is waiting for."""
    graph = nx.DiGraph()
    graph.add_nodes_from(sorted(members))
    for rule in sorted(rules, key=lambda rule: rule.id):
        if rule.obtains in members:
            for item in missing_items(rule, available):
                if item in members:
                    graph.add_edge(rule.obtains, item)
    return graph


def _links(rules: Iterable[Rule], members: Collection[str]) -> nx.DiGraph:
    """Like `_needs`, but for the shape alone: every mention counts, whatever is available."""
    graph = nx.DiGraph()
    for rule in sorted(rules, key=lambda rule: rule.id):
        if rule.obtains in members:
            for item in sorted({item for group in rule.requires for item in group.items}):
                if item in members:
                    graph.add_edge(rule.obtains, item)
    return graph


def _loop(members: Collection[str], routes: Collection[str], needs: nx.DiGraph) -> Loop:
    items = tuple(sorted(members))
    examples = tuple(_shortest_loop(needs, item) for item in items)
    return Loop(items, tuple(sorted(routes)), examples)


def _shortest_loop(needs: nx.DiGraph, start: str) -> tuple[str, ...]:
    ways_back = (nx.shortest_path(needs, successor, start) for successor in needs.successors(start))
    shortest = min(ways_back, key=lambda path: (len(path), path))
    return (start, *shortest[:-1])
