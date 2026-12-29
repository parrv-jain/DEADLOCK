import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { DescribeInput } from "@/components/describe-input";
import { ModeBanner } from "@/components/mode-banner";
import { Alternatives } from "@/components/plan/alternatives";
import { Board } from "@/components/plan/board";
import { ChangeSummary } from "@/components/plan/change-summary";
import { Overview } from "@/components/plan/overview";
import { Timeline } from "@/components/plan/timeline";
import { Sources } from "@/components/rules/sources";
import { ScenarioCards } from "@/components/scenario-picker";
import type { PlanResponse } from "@/lib/api/schema";
import { itemNames } from "@/lib/view";
import { onHold, planReply, replanReply } from "@/tests/fixtures";

const none = () => {};
const text = (element: ReactElement) =>
  renderToStaticMarkup(element)
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");
const board = (response: PlanResponse) =>
  text(
    <Board
      response={response}
      rules={[]}
      nameOf={itemNames(response)}
      busy={false}
      onAction={none}
      onHave={none}
      onAnswer={none}
    />,
  );

test("the flood comes first in the list of demonstrations", () => {
  const scenario = (id: string) => ({
    id,
    title: `Title ${id}`,
    description: "About it",
    held: [],
    goals: ["DOC_A"],
  });
  const shown = text(
    <ScenarioCards
      scenarios={[scenario("other"), scenario("flood")]}
      busy={false}
      onOpen={none}
    />,
  );
  assert.ok(shown.indexOf("Title flood") < shown.indexOf("Title other"));
});

test("an empty list of demonstrations is explained", () => {
  assert.match(
    text(<ScenarioCards scenarios={[]} busy={false} onOpen={none} />),
    /no demonstrations/,
  );
});

test("a plan shows every step with its real values", () => {
  const response = planReply();
  const shown = board(response);
  for (const step of response.result.plan!.steps) {
    assert.ok(shown.includes(step.title));
    assert.ok(shown.includes(step.office));
  }
  assert.match(shown, /Do now/);
  assert.match(shown, /Fictional rule/);
  assert.doesNotMatch(shown, /On hold/);
  const overview = text(<Overview response={response} />);
  assert.match(overview, /13 days/);
  assert.match(overview, /₹800/);
  assert.match(overview, /Proven best/);
  assert.match(overview, /estimate/);
});

test("a missing document is not called a deadlock, a circular one is", () => {
  const missing = board(onHold("missing_prerequisite"));
  assert.match(missing, /Something is missing/);
  assert.doesNotMatch(missing, /Genuine deadlock/);
  assert.match(missing, /search for ways out is limited/);

  const circular = onHold("circular");
  const [{ item }] = circular.board.on_hold;
  assert.match(board(circular), /Waiting for a deadlock/);
  circular.result.analysis.deadlocks = [
    {
      id: "deadlock-1",
      items: [item],
      routes: [],
      example: [],
      possible_escapes: [],
      explanation: "The loop, explained by the backend.",
    },
  ];
  assert.match(board(circular), /Genuine deadlock/);
  assert.match(board(circular), /explained by the backend/);
});

test("a gap in the data is named as one", () => {
  assert.match(
    board(onHold("no_verified_route")),
    /No verified rule yet/,
  );
});

test("running out of time is not reported as impossible", () => {
  const response = planReply();
  response.result.outcome = "time_limit";
  response.result.plan = null;
  response.board = { do_now: [], do_next: [], on_hold: [] };
  assert.match(board(response), /does not mean that recovery is impossible/);
  assert.match(
    text(
      <Alternatives
        response={response}
        nameOf={String}
        busy={false}
        onChange={none}
      />,
    ),
    /no plan to compare/,
  );
});

test("only plans from the reply are compared", () => {
  const response = planReply();
  const shown = () =>
    text(
      <Alternatives
        response={response}
        nameOf={itemNames(response)}
        busy={false}
        onChange={none}
      />,
    );
  assert.match(shown(), /2 plans to choose from/);
  assert.match(shown(), /13 days slower/);
  response.result.alternatives = [];
  assert.match(shown(), /One plan is best/);
});

test("the timeline says what is not included", () => {
  const response = planReply();
  const shown = text(
    <Timeline plan={response.result.plan!} nameOf={itemNames(response)} />,
  );
  assert.match(shown, /estimates, not promised dates/);
  assert.match(shown, /Weekends, holidays and appointments are not included/);
  assert.match(shown, /Day 3 to day 13/);
});

test("before and after come from the reply", () => {
  const response = replanReply();
  const shown = text(
    <ChangeSummary
      latest={{
        label: "Refused",
        changes: response.changes,
        previous: response.previous,
      }}
      headline={response.result.headline}
      deadlocks={response.result.analysis.deadlocks}
      nameOf={itemNames(response)}
      onDismiss={none}
    />,
  );
  assert.match(shown, /13 days 26 days 13 days more/);
  assert.match(shown, /Order a birth record by post/);
  assert.match(shown, /refused by the office/);
});

test("fiction and real rules carry different banners, and fiction has no links", () => {
  assert.match(
    text(<ModeBanner mode="demo" scenario={null} />),
    /rules are fictional/,
  );
  const real = text(<ModeBanner mode="verified" scenario={null} />);
  assert.match(real, /coverage not complete/);
  assert.doesNotMatch(real, /fictional/);
  const sources = planReply().result.plan!.steps[0].sources;
  assert.doesNotMatch(
    renderToStaticMarkup(<Sources sources={sources} dataset="synthetic" />),
    /href/,
  );
});

test("free text stays off until something can read it", () => {
  const off = renderToStaticMarkup(<DescribeInput />);
  assert.match(off, /Not available yet/);
  assert.match(off, /<textarea[^>]*disabled/);
  assert.doesNotMatch(
    renderToStaticMarkup(<DescribeInput onSubmit={async () => {}} />),
    /Not available yet/,
  );
});
