"""The AND/OR graph with results attached, as plain nodes and edges for any drawing library."""

from dataclasses import dataclass
from enum import StrEnum

import networkx as nx

from app.engine.graph import EdgeType, NodeType, build_graph, goal_node
from app.engine.results import Analysis
from app.rules.models import ItemKind, RuleSet


class Logic(StrEnum):
    """How many incoming edges a node needs."""

    ANY = "any"  # OR: one route is enough.
    ALL = "all"  # AND: every group and condition.
    AT_LEAST = "at_least"  # `at_least` of the options.


@dataclass(frozen=True)
class GraphNode:
    id: str
    type: NodeType
    label: str
    status: str  # The status of the item, route or goal; met/unmet/unknown for the others.
    logic: Logic | None
    at_least: int | None
    item_kind: ItemKind | None
    item: str | None
    rule: str | None
    in_cycle: bool
    in_deadlock: bool


@dataclass(frozen=True)
class GraphEdge:
    id: str
    source: str
    target: str
    type: EdgeType
    in_deadlock: bool


@dataclass(frozen=True)
class GraphView:
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]


def graph_view(rule_set: RuleSet, analysis: Analysis, *, whole_dataset: bool = False) -> GraphView:
    """Only what leads to the goals, unless there are none or `whole_dataset` is set.

    Excluded routes are included with status `excluded`, so that they can be shown as leads.
    """
    goals = [goal.item for goal in analysis.goals]
    graph = build_graph(rule_set.items.values(), rule_set.rules.values(), goals)
    if goals and not whole_dataset:
        keep = {goal_node(goal) for goal in goals}
        for goal in goals:
            keep |= nx.ancestors(graph, goal_node(goal))
        graph = graph.subgraph(keep)

    items = {item.id: item for item in analysis.items}
    routes = {route.id: route for route in analysis.routes}
    goal_status = {goal.item: goal.status for goal in analysis.goals}
    cycle_items = {item for cycle in analysis.cycles for item in cycle.items}
    cycle_routes = {route for cycle in analysis.cycles for route in cycle.routes}
    deadlock_items = {item for deadlock in analysis.deadlocks for item in deadlock.items}
    deadlock_routes = {route for deadlock in analysis.deadlocks for route in deadlock.routes}

    def node(node_id: str) -> GraphNode:
        data = graph.nodes[node_id]
        item_id, rule_id = data.get("item"), data.get("rule")
        logic, at_least, kind = None, None, None
        in_cycle, in_deadlock = item_id in cycle_items, item_id in deadlock_items
        match data["type"]:
            case NodeType.ITEM:
                item = items[item_id]
                label, status, kind = item.name, item.status, item.kind
                logic = Logic.ANY
            case NodeType.GOAL:
                label, status = items[item_id].name, goal_status[item_id]
                in_cycle = in_deadlock = False
            case NodeType.ROUTE:
                label, status = routes[rule_id].title, routes[rule_id].status
                logic = Logic.ALL
                in_cycle, in_deadlock = rule_id in cycle_routes, rule_id in deadlock_routes
            case NodeType.GROUP:
                group = routes[rule_id].groups[data["index"]]
                label = group.purpose or f"{group.at_least} of {len(group.options)}"
                status = "met" if group.met else "unmet"
                logic, at_least = Logic.AT_LEAST, group.at_least
                members = set(group.options)
                in_cycle = rule_id in cycle_routes and bool(members & cycle_items)
                in_deadlock = (
                    not group.met and rule_id in deadlock_routes and bool(members & deadlock_items)
                )
            case NodeType.CONDITION:
                condition = routes[rule_id].conditions[data["index"]]
                label, status = condition.description, condition.answer
        return GraphNode(
            node_id, data["type"], label, str(status), logic, at_least, kind, item_id, rule_id,
            in_cycle, in_deadlock,
        )  # fmt: skip

    nodes = {node_id: node(node_id) for node_id in sorted(graph.nodes)}
    edges = [
        GraphEdge(
            id=f"{source}->{target}",
            source=source,
            target=target,
            type=graph.edges[source, target]["type"],
            in_deadlock=nodes[source].in_deadlock and nodes[target].in_deadlock,
        )
        for source, target in sorted(graph.edges)
    ]
    return GraphView(tuple(nodes.values()), tuple(edges))
