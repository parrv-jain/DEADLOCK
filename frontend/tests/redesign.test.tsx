/** What the dashboard says first, and how the demonstrations are arranged. */
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { DependencyList } from "@/components/graph/dependency-list";
import { Alternatives } from "@/components/plan/alternatives";
import { ChecklistView } from "@/components/plan/checklist";
import { Overview } from "@/components/plan/overview";
import type { PlanResponse } from "@/lib/api/schema";
import { FEATURED, groupDemos } from "@/lib/demos";
import { isCoverageGap, itemNames, nextUp } from "@/lib/view";
import { onHold, planReply } from "@/tests/fixtures";

const none = () => {};
const text = (element: ReactElement) =>
  renderToStaticMarkup(element)
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");
const blocked = (reason: Parameters<typeof onHold>[0]): PlanResponse => {
  const response = onHold(reason);
  response.result.outcome = "blocked";
  response.result.plan = null;
  response.board.do_now = [];
  response.board.do_next = [];
  response.progress = [];
  return response;
};

test("the first thing to do is a step that can start now", () => {
  const response = planReply();
  const next = nextUp(response);
  assert.equal(next?.kind, "step");
  assert.ok(
    next?.kind === "step" && response.board.do_now.includes(next.step.route),
  );
});

test("a goal that is stuck leads to the smallest thing that would open it", () => {
  const response = blocked("circular");
  response.board.on_hold[0].unlock_options = {
    sets: [["DOC_X", "DOC_Y"], ["DOC_Z"]],
    is_complete: true,
  } as never;
  const next = nextUp(response);
  assert.ok(next?.kind === "unlock");
  assert.deepEqual(next.items, ["DOC_Z"]);
});

test("missing coverage is a gap in the data, a deadlock is not", () => {
  const gap = blocked("no_verified_route");
  assert.equal(isCoverageGap(gap), true);
  const shown = text(<Overview response={gap} />);
  assert.match(shown, /We lack verified information/);
  assert.match(shown, /does not mean that recovery is impossible/);
  // Nothing is planned, so nothing is known. That is not zero.
  assert.match(shown, /Time left Not known/);

  for (const reason of ["circular", "missing_prerequisite", "route_refused"] as const) {
    assert.equal(isCoverageGap(blocked(reason)), false, reason);
  }
});

test("every demonstration appears once, also a new one", () => {
  const scenario = (id: string) => ({
    id,
    title: id,
    description: "",
    held: [],
    goals: [],
  });
  const ids = ["brand_new", "deadlock", FEATURED, "plan_choices"];
  const groups = groupDemos(ids.map(scenario));
  assert.deepEqual(
    groups.flatMap((group) => group.scenarios.map(({ id }) => id)).sort(),
    ["brand_new", "deadlock", "plan_choices"],
  );
  assert.ok(groups.every((group) => group.scenarios.length > 0));
});

test("an objective that was not solved is not given a result", () => {
  const response = planReply();
  assert.ok(
    !response.result.solver_runs.some(([objective]) => objective === "balanced"),
  );
  const shown = text(
    <Alternatives
      response={response}
      nameOf={itemNames(response)}
      busy={false}
      onChange={none}
    />,
  );
  assert.match(shown, /Balanced Not worked out yet\./);
});

test("the list says the same as the drawing", () => {
  const response = planReply();
  const shown = text(
    <DependencyList response={response} nameOf={itemNames(response)} />,
  );
  for (const route of response.result.analysis.routes) {
    assert.ok(shown.includes(route.title), route.title);
  }
});

test("a reason that all goals share is said once", () => {
  const response = planReply();
  const guidance = (item: string) => ({
    item,
    item_name: `Name ${item}`,
    kind: "unverified_rules",
    explanation: "Nobody has confirmed a way.",
    next_steps: ["Ask the office."],
    routes: [],
  });
  response.checklist = {
    entries: [],
    blocked: [guidance("DOC_A"), guidance("DOC_B")] as never,
  };
  const shown = text(
    <ChecklistView
      response={response}
      nameOf={String}
      busy={false}
      onAction={none}
      onAnswer={none}
      onPlanAgain={none}
    />,
  );
  assert.equal(shown.split("Nobody has confirmed a way.").length, 2);
  assert.match(shown, /Name DOC_A .*Name DOC_B/);
});
