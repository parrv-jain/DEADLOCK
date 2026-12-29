import assert from "node:assert/strict";
import { test } from "node:test";

import { layoutGraph } from "@/lib/graph-layout";
import { graphForPlan, nodeState } from "@/lib/graph-view";
import { parseNumberAnswer, parseRupees, rupees } from "@/lib/format";
import { emptyDraft } from "@/lib/session";
import { isUseful } from "@/lib/view";
import {
  firstOpenStep,
  fitsCatalogue,
  setFact,
  setHeld,
  stepProblem,
} from "@/lib/wizard";
import type { Catalogue, GraphNode } from "@/lib/api/schema";
import { planReply, replanReply } from "@/tests/fixtures";

test("the wizard asks for an incident, a goal and a weight", () => {
  const draft = emptyDraft();
  assert.match(stepProblem(0, draft)!, /what happened/);
  draft.incident = "flood";
  assert.equal(stepProblem(0, draft), null);
  assert.equal(firstOpenStep(draft), 2);
  draft.case.goals = ["DOC_A"];
  assert.equal(firstOpenStep(draft), null);
  draft.preferences = {
    objective: "balanced",
    weights: { time: 0, cost: 0, visits: 0 },
  };
  assert.equal(firstOpenStep(draft), 3);
});

test("a document that is still there cannot be a goal", () => {
  const start = { ...emptyDraft().case, goals: ["DOC_A", "DOC_B"] };
  const next = setHeld(start, "DOC_A");
  assert.deepEqual(next.held, ["DOC_A"]);
  assert.deepEqual(next.goals, ["DOC_B"]);
});

test("not sure removes an answer instead of sending no", () => {
  const start = setFact(emptyDraft().case, "FACT", false);
  assert.deepEqual(start.facts, { FACT: false });
  assert.deepEqual(setFact(start, "FACT", null).facts, {});
});

test("numbers that look like an ID are not accepted", () => {
  assert.equal(parseNumberAnswer("12"), 12);
  for (const text of ["123456789012", "ABCDE1234F", "-1", "1.5", ""]) {
    assert.equal(parseNumberAnswer(text), null, text);
  }
  assert.equal(parseRupees("150.5"), 15050);
  assert.equal(parseRupees("1,50"), null);
  assert.match(rupees(230000), /2,300/);
});

test("answers from another set of rules are noticed", () => {
  const draft = emptyDraft();
  const catalogue = {
    documents: [{ id: "DOC_A" }],
    evidence: [],
    questions: [],
    benefits: [],
  } as unknown as Catalogue;
  draft.case.goals = ["DOC_A"];
  assert.equal(fitsCatalogue(draft, catalogue), true);
  draft.case.held = ["DOC_REAL"];
  assert.equal(fitsCatalogue(draft, catalogue), false);
});

test("a repeated refusal is not offered again", () => {
  const event = (route: string) =>
    ({
      type: "route_refused",
      route,
      paid_paise: null,
      visits: null,
      days: null,
    }) as const;
  const reply = replanReply();
  const [refused] = reply.case.refused_routes;
  assert.equal(isUseful(event(refused), reply), false);
  assert.equal(isUseful(event("another"), reply), true);
});

test("boxes never overlap, even with loops", () => {
  const { graph } = planReply();
  const boxes = graph.nodes.map(({ id }) => ({ id, width: 230, height: 90 }));
  const first = graph.edges[0];
  const loop = { source: first.target, target: first.source };
  const places = layoutGraph(boxes, [...graph.edges, loop]);
  assert.equal(places.size, boxes.length);
  for (const a of boxes) {
    for (const b of boxes) {
      if (a.id >= b.id) continue;
      const p = places.get(a.id)!;
      const q = places.get(b.id)!;
      const apart =
        Math.abs(p.x - q.x) >= a.width || Math.abs(p.y - q.y) >= a.height;
      assert.ok(apart, `${a.id} overlaps ${b.id}`);
    }
  }
});

test("a loop is drawn as a deadlock only when the backend says so", () => {
  const node = {
    ...planReply().graph.nodes[0],
    status: "blocked",
    in_cycle: true,
    in_deadlock: false,
  } satisfies GraphNode;
  assert.equal(nodeState(node).tone, "blocked");
  assert.equal(nodeState({ ...node, in_deadlock: true }).tone, "deadlock");
});

test("the plan view shows the routes of the plan and no others", () => {
  const { graph, result } = planReply();
  const shown = graphForPlan(graph, result.plan!);
  assert.deepEqual(
    shown.nodes
      .filter((node) => node.type === "route")
      .map((node) => node.rule)
      .sort(),
    result.plan!.steps.map((step) => step.route).sort(),
  );
});
