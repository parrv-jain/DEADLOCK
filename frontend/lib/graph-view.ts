/** Which part of the backend's graph to draw, and how to describe the state of each node. */
import type {
  GraphEdge,
  GraphNode,
  GraphView,
  Plan,
  RouteResult,
} from "@/lib/api/schema";

export type NodeTone =
  | "held"
  | "running"
  | "ready"
  | "later"
  | "blocked"
  | "deadlock"
  | "unverified"
  | "unused";

export type NodeState = { tone: NodeTone; label: string };

export const TONE_LABELS: Record<NodeTone, string> = {
  held: "You have it",
  running: "Applied for, not here yet",
  ready: "Can be done now",
  later: "Possible after earlier steps",
  blocked: "Blocked or refused",
  deadlock: "Genuine deadlock",
  unverified: "Unverified lead, not used",
  unused: "Does not apply or not needed",
};

/** Deadlocks come only from `in_deadlock`, which the backend sets. A loop alone is not one. */
export function nodeState(node: GraphNode, route?: RouteResult): NodeState {
  if (node.in_deadlock) return { tone: "deadlock", label: "In a deadlock" };
  switch (node.status) {
    case "held":
      return { tone: "held", label: "You have it" };
    case "in_progress":
      return { tone: "running", label: "Applied for, not here yet" };
    case "other_in_progress":
      return { tone: "unused", label: "Another application is in progress" };
    case "met":
      return node.type === "condition"
        ? { tone: "held", label: "Applies to you" }
        : { tone: "ready", label: "Can be met" };
    case "recoverable_now":
      return { tone: "ready", label: "Can be obtained now" };
    case "ready":
      return { tone: "ready", label: "Can start now" };
    case "achievable":
      return { tone: "ready", label: "Within reach" };
    case "recoverable_later":
      return { tone: "later", label: "Can be obtained later" };
    case "later":
      return { tone: "later", label: "After earlier steps" };
    case "unknown":
      return { tone: "later", label: "Not answered yet" };
    case "not_needed":
      return { tone: "unused", label: "Not needed" };
    case "needs_own_result":
      return { tone: "unused", label: "Needs its own result" };
    case "unmet":
      return node.type === "condition"
        ? { tone: "unused", label: "Does not apply" }
        : { tone: "blocked", label: "Cannot be met yet" };
    case "excluded":
      if (route?.excluded_because === "unverified") {
        return { tone: "unverified", label: "Unverified lead" };
      }
      if (route?.excluded_because === "refused") {
        return { tone: "blocked", label: "Refused" };
      }
      if (route?.excluded_because === "unsupported_application") {
        return { tone: "blocked", label: "Applied for, but not supported" };
      }
      if (route?.excluded_because === "eligibility_unknown") {
        return { tone: "later", label: "Needs an answer" };
      }
      return { tone: "unused", label: "Does not apply" };
    default:
      return { tone: "blocked", label: "Blocked" };
  }
}

/** "all" or "any", for nodes where more than one thing leads in. */
export function logicText(node: GraphNode, incoming: number): string | null {
  if (incoming < 2 && node.logic !== "at_least") return null;
  if (node.logic === "all") return `Needs all ${incoming}`;
  if (node.logic === "any") return `Any 1 of ${incoming} routes`;
  if (node.logic === "at_least" && incoming > 1) {
    return `Any ${node.at_least ?? 1} of ${incoming}`;
  }
  return null;
}

/** Everything that leads to one goal. */
export function graphForGoal(graph: GraphView, item: string): GraphView {
  const goal = graph.nodes.find(
    (node) => node.type === "goal" && node.item === item,
  );
  if (!goal) return graph;
  const keep = new Set([goal.id]);
  const queue = [goal.id];
  while (queue.length) {
    const id = queue.pop()!;
    for (const edge of graph.edges) {
      if (edge.target === id && !keep.has(edge.source)) {
        keep.add(edge.source);
        queue.push(edge.source);
      }
    }
  }
  return only(graph, keep, () => true);
}

/** Only the routes the plan uses, with what each of them hands over. */
export function graphForPlan(graph: GraphView, plan: Plan): GraphView {
  const routes = new Set(plan.steps.map((step) => step.route));
  const items = new Set(
    plan.steps.flatMap((step) => [
      step.obtains,
      ...step.uses.flatMap((use) => use.items),
    ]),
  );
  const usedBy = new Map(
    plan.steps.map((step) => [
      step.route,
      new Set(step.uses.flatMap((use) => use.items)),
    ]),
  );
  const nodes = new Map(graph.nodes.map((node) => [node.id, node]));
  const goals = new Set(plan.goals);
  const keep = new Set(
    graph.nodes
      .filter((node) => {
        if (node.type === "item") return items.has(node.item!);
        if (node.type === "goal") return goals.has(node.item!);
        return routes.has(node.rule!);
      })
      .map((node) => node.id),
  );
  return only(graph, keep, (edge) => {
    if (edge.type !== "option") return true;
    const item = nodes.get(edge.source)?.item;
    const rule = nodes.get(edge.target)?.rule;
    return Boolean(item && rule && usedBy.get(rule)?.has(item));
  });
}

function only(
  graph: GraphView,
  keep: Set<string>,
  wanted: (edge: GraphEdge) => boolean,
): GraphView {
  return {
    nodes: graph.nodes.filter((node) => keep.has(node.id)),
    edges: graph.edges.filter(
      (edge) =>
        keep.has(edge.source) && keep.has(edge.target) && wanted(edge),
    ),
  };
}
