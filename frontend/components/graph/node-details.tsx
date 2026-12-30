import type { ReactNode } from "react";

import { KINDS, kindOf } from "@/components/graph/nodes";
import { routeText } from "@/components/plan/on-hold";
import { Requirements } from "@/components/rules/rule-details";
import { Sources } from "@/components/rules/sources";
import type { GraphNode, PlanResponse, RuleInfo } from "@/lib/api/schema";
import { nodeState } from "@/lib/graph-view";
import { list, question } from "@/lib/format";
import { ANSWERS, CYCLES, ITEM_STATUS, RULE_STATUS } from "@/lib/labels";
import type { NameOf } from "@/lib/view";

export function NodeDetails({
  node,
  response,
  rules,
  nameOf,
}: {
  node: GraphNode;
  response: PlanResponse;
  rules: RuleInfo[];
  nameOf: NameOf;
}) {
  const { analysis, dataset } = response.result;
  const route = analysis.routes.find((entry) => entry.id === node.rule);
  const rule = rules.find((entry) => entry.id === node.rule);
  const item = analysis.items.find((entry) => entry.id === node.item);
  const cycle = analysis.cycles.find(
    (entry) =>
      (node.item && entry.items.includes(node.item)) ||
      (node.rule && entry.routes.includes(node.rule)),
  );
  return (
    <div className="space-y-3">
      <div>
        <p className="text-sm text-muted-foreground">
          {KINDS[kindOf(node)].label}
        </p>
        <h3 className="text-lg font-bold">{question(node.label)}</h3>
        <p>{nodeState(node, route).label}</p>
      </div>
      {item && (node.type === "item" || node.type === "goal") && (
        <>
          <p>{item.explanation}</p>
          <Row title="Status">{ITEM_STATUS[item.status]}</Row>
          {item.routes.length > 0 && (
            <Row title="Ways to get it">
              {item.routes
                .map((id) => analysis.routes.find((r) => r.id === id)?.title)
                .filter(Boolean)
                .join("; ")}
            </Row>
          )}
        </>
      )}
      {route && node.type !== "item" && node.type !== "goal" && (
        <>
          {node.type !== "route" && <Row title="Part of">{route.title}</Row>}
          <Row title="Office">{route.office}</Row>
          <Row title="Gives you">{nameOf(route.obtains)}</Row>
          <Row title="Result">{routeText(route, nameOf)}</Row>
          <Row title="Needs">
            <Requirements
              nameOf={nameOf}
              groups={route.groups.map((group) => ({
                purpose: group.purpose,
                items: group.options,
                at_least: group.at_least,
              }))}
            />
          </Row>
          {route.conditions.length > 0 && (
            <Row title="Who it is for">
              {route.conditions
                .map((c) => `${question(c.description)} (${ANSWERS[c.answer].toLowerCase()})`)
                .join("; ")}
            </Row>
          )}
          <Row title="Rule">
            {dataset === "synthetic"
              ? "Fictional"
              : RULE_STATUS[route.rule_status]}
          </Row>
          {rule && (
            <Row title="Source">
              <Sources sources={rule.sources} dataset={dataset} />
            </Row>
          )}
        </>
      )}
      {cycle && (node.in_cycle || node.in_deadlock) && (
        <Row title={CYCLES[cycle.status]}>
          {list(cycle.items.map(nameOf))}. {cycle.explanation}
        </Row>
      )}
    </div>
  );
}

function Row({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-sm font-bold text-muted-foreground">{title}</p>
      <div className="break-words">{children}</div>
    </div>
  );
}
