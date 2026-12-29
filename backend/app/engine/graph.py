"""The AND/OR graph.

Requirements are never flattened into item-to-item edges. Each step of the logic has its own node:

    item --option--> group --requires--> route --obtains--> item --goal--> goal
                     condition --eligibility--> route

An item needs ANY incoming route, a group AT LEAST k incoming items, a route ALL incoming groups
and conditions.
"""

from collections.abc import Iterable
from enum import StrEnum

import networkx as nx

from app.rules.models import Item, Rule


class NodeType(StrEnum):
    ITEM = "item"
    GROUP = "group"
    ROUTE = "route"
    CONDITION = "condition"
    GOAL = "goal"


class EdgeType(StrEnum):
    OPTION = "option"
    REQUIRES = "requires"
    OBTAINS = "obtains"
    ELIGIBILITY = "eligibility"
    GOAL = "goal"


def item_node(item_id: str) -> str:
    return f"item:{item_id}"


def route_node(rule_id: str) -> str:
    return f"route:{rule_id}"


def group_node(rule_id: str, index: int) -> str:
    return f"group:{rule_id}:{index}"


def condition_node(rule_id: str, index: int) -> str:
    return f"condition:{rule_id}:{index}"


def goal_node(item_id: str) -> str:
    return f"goal:{item_id}"


def build_graph(
    items: Iterable[Item], rules: Iterable[Rule], goals: Iterable[str] = ()
) -> nx.DiGraph:
    """Nodes and edges are added in sorted order, so equal input gives an identical graph."""
    graph = nx.DiGraph()
    for item in sorted(items, key=lambda item: item.id):
        graph.add_node(item_node(item.id), type=NodeType.ITEM, item=item.id)
    for rule in sorted(rules, key=lambda rule: rule.id):
        route = route_node(rule.id)
        graph.add_node(route, type=NodeType.ROUTE, rule=rule.id)
        graph.add_edge(route, item_node(rule.obtains), type=EdgeType.OBTAINS)
        for index, group in enumerate(rule.requires):
            node = group_node(rule.id, index)
            graph.add_node(node, type=NodeType.GROUP, rule=rule.id, index=index)
            graph.add_edge(node, route, type=EdgeType.REQUIRES)
            for item_id in sorted(group.items):
                graph.add_edge(item_node(item_id), node, type=EdgeType.OPTION)
        for index in range(len(rule.eligibility)):
            node = condition_node(rule.id, index)
            graph.add_node(node, type=NodeType.CONDITION, rule=rule.id, index=index)
            graph.add_edge(node, route, type=EdgeType.ELIGIBILITY)
    for goal in sorted(goals):
        graph.add_node(goal_node(goal), type=NodeType.GOAL, item=goal)
        graph.add_edge(item_node(goal), goal_node(goal), type=EdgeType.GOAL)
    return graph
