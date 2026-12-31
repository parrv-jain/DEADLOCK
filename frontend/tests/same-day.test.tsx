/** Results that come at once: visible, in order, and never mistaken for an unknown time. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";

import { ActionCard } from "@/components/plan/action-card";
import { Alternatives } from "@/components/plan/alternatives";
import { Board } from "@/components/plan/board";
import { ChangeSummary } from "@/components/plan/change-summary";
import { Overview } from "@/components/plan/overview";
import { ticks, Timeline } from "@/components/plan/timeline";
import type { Plan, PlanResponse, PlanStep } from "@/lib/api/schema";
import { alongside, elapsedText, startText, stepNumbers } from "@/lib/view";

import { planReply, replanReply } from "@/tests/fixtures";

type Place = [
  route: string,
  day: number,
  order: number,
  days: number,
  after?: string[],
];

/** A real reply, with its steps replaced by the given ones. */
function reply(places: Place[]): PlanResponse {
  const response = planReply();
  const { plan } = response.result;
  const steps: PlanStep[] = places.map(([route, day, order, days, after], i) => ({
    ...plan!.steps[0],
    number: i + 1,
    route,
    obtains: `DOC_${route}`,
    start_day: day,
    order_in_day: order,
    finish_day: day + days,
    duration_days: days,
    duration_basis: "official",
    is_immediate: days === 0,
    after: after ?? [],
    bucket: after ? "do_next" : "do_now",
  }));
  const stages: Plan["stages"] = [];
  for (const step of steps) {
    const last = stages.at(-1);
    if (
      last?.start_day === step.start_day &&
      last.order_in_day === step.order_in_day
    ) {
      last.routes.push(step.route);
    } else {
      stages.push({
        start_day: step.start_day,
        order_in_day: step.order_in_day,
        routes: [step.route],
      });
    }
  }
  const days = Math.max(...steps.map((step) => step.finish_day));
  response.result.plan = {
    ...plan!,
    steps,
    stages,
    totals: { ...plan!.totals, elapsed_days: days },
    processing_days: steps.reduce((sum, step) => sum + step.duration_days, 0),
    estimated: [],
  };
  response.board.do_now = steps.filter((s) => !s.after.length).map((s) => s.route);
  response.board.do_next = steps.filter((s) => s.after.length).map((s) => s.route);
  return response;
}

const html = renderToStaticMarkup;
const text = (element: React.ReactElement) =>
  html(element)
    .replace(/<!-- -->/g, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ");
const nothing = () => {};
const timeline = (response: PlanResponse) => (
  <Timeline plan={response.result.plan!} nameOf={String} />
);

const ONE_DAY = reply([
  ["a", 0, 1, 0],
  ["b", 0, 2, 0, ["a"]],
  ["c", 0, 2, 0, ["a"]],
  ["d", 0, 3, 0, ["b", "c"]],
]);
const MIXED = reply([
  ["a", 0, 1, 0],
  ["b", 0, 2, 3, ["a"]],
  ["c", 3, 1, 0, ["b"]],
  ["d", 3, 2, 4, ["c"]],
]);

test("a plan that takes no days says so in words", () => {
  const shown = text(timeline(ONE_DAY));
  assert.match(shown, /All on the same day, from start to finish/);
  assert.doesNotMatch(shown, /0 days|unknown/i);
  assert.match(text(<Overview response={ONE_DAY} />), /Time left Same day/);
  assert.equal(elapsedText(0), "Same day");
  assert.equal(elapsedText(1), "1 day");
});

test("every step has a visible mark, and only real days have a length", () => {
  const drawn = html(timeline(MIXED));
  const marks = [...drawn.matchAll(/data-mark="([^"]+)" class="([^"]+)" style="([^"]+)"/g)];
  assert.deepEqual(
    marks.map(([, kind]) => kind),
    ["at-once", "days", "at-once", "days"],
  );
  for (const [, kind, classes, style] of marks) {
    assert.match(classes, /bg-teal/);
    if (kind === "at-once") {
      assert.match(classes, /size-4/);
      assert.doesNotMatch(style, /width/);
    }
  }
  // Three and four days of seven.
  assert.match(marks[1][3], /width:42\.8/);
  assert.match(marks[3][3], /left:42\.8.*width:57\.1/);
});

test("a scale without days has only day 0", () => {
  assert.deepEqual(ticks(0), [0]);
  assert.deepEqual(ticks(3), [0, 1, 2, 3]);
});

test("the order within a day can be read without the drawing", () => {
  const shown = text(timeline(ONE_DAY));
  assert.match(shown, /1 DOC_a Right away, result at once Needs no other step/);
  assert.match(shown, /2 DOC_b Same day, result at once After: DOC_a\. At the same time as step 3/);
  assert.match(shown, /3 DOC_c Same day, result at once After: DOC_a\. At the same time as step 2/);
  assert.match(shown, /4 DOC_d Same day, result at once After: DOC_b and DOC_c/);
  assert.match(shown, /listed in the order to do them/);
});

test("days before and after an immediate result", () => {
  const shown = text(timeline(MIXED));
  assert.match(shown, /7 days from start to finish/);
  assert.match(shown, /2 DOC_b Same day to day 3, 3 days/);
  assert.match(shown, /3 DOC_c Day 3, result at once/);
  assert.match(shown, /4 DOC_d Day 3 to day 7, 4 days/);
});

test("a plan without immediate results explains none", () => {
  const shown = text(timeline(planReply()));
  assert.doesNotMatch(shown, /at once/);
});

test("the cards agree with the timeline", () => {
  const { plan } = ONE_DAY.result;
  assert.deepEqual(plan!.steps.map(startText), [
    "Right away",
    "Same day",
    "Same day",
    "Same day",
  ]);
  assert.equal(stepNumbers(["c", "b"], plan!), "steps 2 and 3");
  assert.deepEqual(alongside(plan!.steps[1], plan!), ["c"]);
  const board = text(
    <Board
      response={ONE_DAY}
      rules={[]}
      nameOf={String}
      busy={false}
      onAction={nothing}
      onHave={nothing}
      onAnswer={nothing}
    />,
  );
  assert.match(board, /Step 1 Right away result at once/);
  assert.match(board, /First: steps 2 and 3, then this on the same day/);
  const card = text(
    <ActionCard
      step={plan!.steps[0]}
      waitsFor={null}
      nameOf={String}
      fictional
      busy={false}
      onAction={nothing}
    />,
  );
  assert.doesNotMatch(card, /First:/);
  assert.match(card, /result at once · /);
});

test("alternatives name a plan without days", () => {
  const response = reply([["a", 0, 1, 0]]);
  response.result.alternatives = [
    { ...MIXED.result.plan!, trade_off: "Compared with the main plan: 7 days slower." },
  ];
  const shown = text(
    <Alternatives
      response={response}
      nameOf={String}
      busy={false}
      onChange={nothing}
    />,
  );
  assert.match(shown, /Time Same day/);
  assert.match(shown, /Time 7 days/);
});

test("a move within the same day is reported as such", () => {
  const { changes, previous } = replanReply();
  const move = {
    ...changes.moved_actions[0],
    title: "The download",
    start_day_before: 0,
    start_day_after: 0,
    order_in_day_before: 2,
    order_in_day_after: 1,
  };
  const latest = {
    label: "Recovered",
    previous,
    changes: { ...changes, moved_actions: [move] },
  };
  const shown = text(
    <ChangeSummary
      latest={latest as never}
      goalsPlanned={2}
      headline=""
      deadlocks={[]}
      nameOf={String}
      onDismiss={nothing}
    />,
  );
  assert.match(shown, /The download: day 0 as before, but earlier that day/);
});
