import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { Alternatives } from "@/components/plan/alternatives";
import { Board } from "@/components/plan/board";
import { ChangeSummary } from "@/components/plan/change-summary";
import { ChecklistView } from "@/components/plan/checklist";
import { GuidanceCard } from "@/components/plan/guidance";
import { PastWork } from "@/components/plan/history";
import { ApplyLink, OfficialLinks } from "@/components/plan/official-links";
import { Overview } from "@/components/plan/overview";
import { PreparationList } from "@/components/plan/preparation";
import { PrintablePlan } from "@/components/plan/printable-plan";
import { ProgressForm, StopForm } from "@/components/plan/progress-form";
import { Timeline } from "@/components/plan/timeline";
import type { Api, ApiProblem } from "@/lib/api/client";
import type {
  Guidance,
  LinkKind,
  OfficialLink,
  PlanResponse,
  Preparation,
  PreparationOption,
  UnavailableRoute,
} from "@/lib/api/schema";
import { nodeState } from "@/lib/graph-view";
import { eventText } from "@/lib/saved";
import {
  createSessionStore,
  emptyDraft,
  STORAGE_KEY,
  type ReplanEvent,
  type Session,
} from "@/lib/session";
import {
  amount,
  changeText,
  elapsedText,
  expectedText,
  isUseful,
  itemNames,
  progressFacts,
} from "@/lib/view";
import { planReply, startedReply, toldReply } from "@/tests/fixtures";

const none = () => {};
const html = (element: ReactElement) => renderToStaticMarkup(element);
const text = (element: ReactElement) =>
  html(element)
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, " ");
/** The controls that can be used, by the name that a screen reader says. */
const controls = (element: ReactElement) =>
  [...html(element).matchAll(/<button([^>]*)>/g)]
    .filter(([, attributes]) => !/\sdisabled=""/.test(attributes))
    .flatMap(([, attributes]) => /aria-label="([^"]*)"/.exec(attributes)?.[1] ?? []);

const board = (response: PlanResponse, busy = false) => (
  <Board
    response={response}
    rules={[]}
    nameOf={itemNames(response)}
    busy={busy}
    onAction={none}
    onHave={none}
    onAnswer={none}
  />
);
const checklist = (response: PlanResponse, busy = false) => (
  <ChecklistView
    response={response}
    nameOf={itemNames(response)}
    busy={busy}
    onAction={none}
    onAnswer={none}
    onPlanAgain={none}
  />
);
const ROUTE = "loss_report_online";
const STARTED: ReplanEvent = {
  type: "application_started",
  route: ROUTE,
  started_on: "2026-01-05",
  fee_paid: false,
  paid_paise: null,
  visits_done: 0,
  time_left: "from_rule",
  days_left: null,
};

// The status of an application

test("only a step that is ready can be started", () => {
  for (const view of [board, checklist]) {
    const starts = controls(view(planReply())).filter((name) =>
      name.startsWith("I have applied"),
    );
    assert.deepEqual(starts, ["I have applied: Report the loss online"]);
  }
});

test("an application in progress offers its own actions, and starts nothing else", () => {
  for (const view of [board, checklist]) {
    const names = controls(view(startedReply()));
    for (const action of [
      "I have received it: Examplia loss report",
      "Update progress: Report the loss online",
      "Office refused: Report the loss online",
      "Stop or undo: Report the loss online",
    ]) {
      assert.ok(names.includes(action), action);
    }
    assert.equal(
      names.some((name) => /^(I have applied|Mark as recovered)/.test(name)),
      false,
    );
  }
});

test("nothing can be reported while something is being saved", () => {
  for (const view of [board, checklist]) {
    assert.equal(
      controls(view(startedReply(), true)).some((name) =>
        /^(I have|Update|Office|Stop|Mark)/.test(name),
      ),
      false,
    );
  }
});

test("in progress is never shown as received", () => {
  const shown = text(board(startedReply()));
  assert.match(shown, /In progress, not here yet/);
  assert.match(shown, /nothing can use them/);
  assert.match(shown, /First: step 1/);
  assert.match(text(<Overview response={startedReply()} />), /0 recovered, 2 in the plan/);
});

test("an application that the plan does not need says so and can still be followed", () => {
  const response = startedReply();
  response.result.plan!.steps.shift();
  response.board.in_progress = [];
  Object.assign(response.progress[0], {
    relied_on: false,
    note: "Your plan does not need this application. Nothing was withdrawn.",
  });
  assert.match(text(board(response)), /does not rely on this application/);
  assert.match(text(board(response)), /Nothing was withdrawn/);
  assert.ok(
    controls(board(response)).includes("Update progress: Report the loss online"),
  );
});

// Time, fees and visits

test("a forecast says what it rests on, and is no promise", () => {
  const [progress] = toldReply().progress;
  assert.match(expectedText(progress), /in 5 days, on 5 February 2026, as you reported\. Not a promise/);
  assert.match(
    expectedText({ ...progress, time_left: "from_rule", usual_days_basis: "estimate" }),
    /by an estimate/,
  );
  assert.match(
    expectedText({ ...progress, time_left: "from_rule", usual_days_basis: "official" }),
    /by the official time/,
  );
  assert.match(expectedText({ ...progress, days_left: 0 }), /Expected today/);
});

test("an overdue application is not finished: its time is unknown", () => {
  const response = toldReply();
  Object.assign(response.progress[0], { days_left: null, is_overdue: true });
  const shown = text(board(response));
  assert.match(shown, /Later than expected/);
  assert.match(shown, /Was expected by 5 February 2026\. Nobody knows/);
  assert.match(shown, /In progress, not here yet/);
});

test("an unknown time makes every total a minimum", () => {
  const response = startedReply();
  assert.match(text(<Overview response={response} />), /Time left At least 12 days/);
  const plan = response.result.plan!;
  const timeline = text(<Timeline plan={plan} nameOf={itemNames(response)} />);
  assert.match(timeline, /At least 12 days from today/);
  assert.match(timeline, /Examplia loss report In progress, end not known/);
  assert.match(timeline, /Not before day 2, takes 10 days/);
  assert.doesNotMatch(timeline, /Day 2 to day/);
  assert.match(
    text(
      <Alternatives
        response={response}
        nameOf={String}
        busy={false}
        onChange={none}
      />,
    ),
    /Time At least 12 days/,
  );
  assert.equal(elapsedText(0, true), "Not known");
  assert.equal(amount("days", 0, true), "Not known");
  assert.equal(amount("days", 3, true), "at least 3 days");
  const { remaining_days } = response.changes;
  assert.equal(changeText("days", remaining_days), "Not known");
});

test("a known time is drawn to scale, an unknown one without an end", () => {
  const marks = ({ result }: PlanResponse) =>
    [
      ...html(<Timeline plan={result.plan!} nameOf={String} />).matchAll(
        /data-mark="([a-z-]+)"/g,
      ),
    ].map(([, mark]) => mark);
  assert.deepEqual(marks(startedReply()), ["open", "days", "days"]);
  assert.deepEqual(marks(toldReply()), ["days", "days", "days"]);
});

test("the comparison names the progress, and no dates that nobody knows", () => {
  const response = startedReply();
  const shown = text(
    <ChangeSummary
      latest={{
        label: "Applied",
        changes: response.changes,
        previous: response.previous,
      }}
      headline={response.result.headline}
      goalsPlanned={2}
      deadlocks={[]}
      nameOf={itemNames(response)}
      onDismiss={none}
    />,
  );
  assert.match(shown, /13 days at least 12 days Not known/);
  assert.match(shown, /Under way: Report the loss online/);
  assert.match(shown, /the dates after it are open/);
  assert.doesNotMatch(shown, /day 1 to day 0/);
});

test("fees and visits say what is done and what is left", () => {
  const [progress] = toldReply().progress;
  const facts = (more: object) => progressFacts({ ...progress, ...more });
  assert.deepEqual(
    facts({ fee_paid: true, paid_paise: 5000, visits_done: 1, visits_left: 2 }),
    ["Fee paid: ₹50", "1 visit made, 2 left"],
  );
  assert.deepEqual(
    facts({ fee_paid: true, paid_paise: null, visits_done: 0, visits_left: 0 }),
    ["Fee paid", "0 visits made, none left"],
  );
  assert.deepEqual(
    facts({ fee_paid: false, fee_left_paise: 9900, visits_done: 0, visits_left: null }),
    ["Fee still to pay: ₹99", "0 visits made"],
  );
  assert.equal(facts({ fee_paid: false, fee_left_paise: null })[0], "Fee still to pay");
});

test("work that was given up stays visible, also if the way is used again", () => {
  const value = { value: null, basis: "unknown" } as const;
  const past = {
    route: ROUTE,
    title: "Report the loss online",
    obtains: "EX_LOSS_REPORT",
    paid_paise: value,
    visits: value,
    days: value,
  };
  const history = {
    applications: [
      { ...past, result: "stopped" as const },
      { ...past, result: "recovered" as const },
    ],
    paid_paise: 0,
    visits: 0,
    processing_days: 0,
    has_unknown_values: true,
    includes_rule_values: false,
  };
  const shown = text(<PastWork history={history} />);
  assert.match(shown, /stopped by you/);
  assert.match(shown, /online: recovered/);
});

// The forms

const form = (more: Partial<Parameters<typeof ProgressForm>[0]> = {}) => (
  <ProgressForm
    before={null}
    daysLeft={null}
    usual={{ days: 10, isEstimate: true, fee: 5000 }}
    today="2026-02-01"
    submit="Applied"
    pending={false}
    problem={null}
    onSubmit={none}
    {...more}
  />
);

test("the form asks for nothing that identifies a person or an application", () => {
  const labels = [...html(form()).matchAll(/<(?:label|legend)[^>]*>([^]*?)<\/(?:label|legend)>/g)]
    .map(([, content]) => content.replace(/<[^>]+>/g, " "))
    .join("|");
  assert.match(labels, /When did you apply\?/);
  assert.doesNotMatch(labels, /number|name|note|reference|phone/i);
  assert.doesNotMatch(html(form()), /<textarea/);
  assert.match(html(form()), /max="2026-02-01"/);
});

test("the usual time is offered only if there is one, and named an estimate", () => {
  assert.match(text(form()), /about 10 days from the day you applied\. This is an estimate/);
  const unknown = form({ usual: { days: null, isEstimate: false, fee: null } });
  assert.doesNotMatch(text(unknown), /Nobody told me/);
  assert.match(html(unknown), /checked=""[^>]*\/>[^]*Nobody can say/);
  assert.doesNotMatch(
    text(form({ usual: { days: 1, isEstimate: false, fee: 0 } })),
    /paid the fee/,
  );
});

test("an update starts from the last report", () => {
  const before = {
    route: ROUTE,
    started_on: "2026-01-20",
    reported_on: "2026-01-25",
    fee_paid: true,
    paid_paise: 5050,
    visits_done: 2,
    time_left: "reported" as const,
    days_left: 12,
  };
  const shown = html(form({ before, daysLeft: 5 }));
  for (const value of ["2026-01-20", "50.5", "2", "5"]) {
    assert.ok(shown.includes(`value="${value}"`), value);
  }
  assert.ok(!shown.includes('value="12"')); // Counted from the day of that report.
});

test("a failed update keeps the form and says why", () => {
  const problem: ApiProblem = {
    kind: "unreachable",
    message: "Your saved cases cannot be reached right now.",
    details: [],
  };
  assert.match(text(form({ problem })), /cannot be reached.*Your current plan is unchanged/);
  assert.match(html(form({ pending: true })), /disabled=""[^>]*>Updating your plan/);
});

test("giving up and a wrong click are two answers, and neither is chosen for the user", () => {
  const shown = <StopForm pending={false} problem={null} onSubmit={none} />;
  assert.match(text(shown), /given this application up/);
  assert.match(text(shown), /never applied/);
  assert.match(text(shown), /does not count on a refund/);
  assert.doesNotMatch(html(shown), /checked=""/);
});

// What to prepare

const option = (name: string, more: Partial<PreparationOption>) => ({
  item: name,
  name,
  description: null,
  kind: "document" as const,
  form: null,
  state: "missing" as const,
  step: null,
  chosen: false,
  ...more,
});

test("groups are all needed, and options are alternatives", () => {
  const preparation: Preparation = {
    groups: [
      {
        purpose: "Proof of address",
        at_least: 1,
        still_needed: 0,
        options: [
          option("Paper A", { state: "available", chosen: true }),
          option("Paper B", {}),
        ],
      },
      {
        purpose: null,
        at_least: 2,
        still_needed: 1,
        options: [
          option("Paper C", { state: "planned", step: 2 }),
          option("Paper D", { state: "in_progress", step: 1 }),
          option("Paper E", { state: "unanswered" }),
        ],
      },
    ],
    one_item_per_group: true,
    conditions: [{ fact: "F", description: "Over 18?: yes", answer: "unknown" }],
    is_ready: false,
  };
  const shown = text(<PreparationList preparation={preparation} />);
  assert.match(shown, /Proof of address \( ?any 1 of 2, ready/);
  assert.match(shown, /Paper A You have it the plan uses this/);
  assert.match(shown, /Paper B Missing also accepted/);
  assert.match(shown, /Requirement 2 \( ?any 2 of 3, 1 still to get/);
  assert.match(shown, /Paper C From step 2/);
  assert.match(shown, /Paper D Applied for, not here yet \(step 1\)/);
  assert.match(shown, /Paper E Needs an answer from you/);
  assert.match(shown, /cannot be used for two/);
  assert.match(shown, /Over 18\? yes \( ?not answered yet/);
});

test("the checklist sorts by status and explains what is only an estimate", () => {
  const response = planReply();
  const shown = text(checklist(response));
  assert.ok(shown.indexOf("Ready to do now (1)") < shown.indexOf("Upcoming (2)"));
  assert.match(shown, /The fee is an estimate/);
  assert.match(shown, /It needs the document that it is meant to replace/);
  assert.match(text(checklist(startedReply())), /In progress \(1\).*Upcoming \(2\)/);
});

test("a plan from an earlier version of the app gets a checklist by planning again", () => {
  const response = planReply();
  response.checklist = null;
  assert.match(text(checklist(response)), /no checklist yet.*Make a new plan/);
});

// Links

const link = (kind: LinkKind, more: Partial<OfficialLink> = {}): OfficialLink => ({
  kind,
  url: `https://example.org/${kind}`,
  title: `Page ${kind}`,
  authority: "Authority A",
  checked_on: null,
  is_lead: false,
  ...more,
});

test("each official page is named for what it is", () => {
  const shown = text(
    <OfficialLinks
      links={[link("form"), link("portal"), link("information"), link("evidence")]}
      dataset="official"
    />,
  );
  assert.match(shown, /Application page: Page form.*Opening it hands nothing in/);
  assert.match(shown, /Official website: Page portal/);
  assert.match(shown, /Official information: Page information.*You cannot apply on this page/);
  assert.match(shown, /Source of the rule: Page evidence/);
});

test("links are safe, and a lead stays a lead", () => {
  const shown = html(
    <OfficialLinks links={[link("form", { is_lead: true })]} dataset="official" />,
  );
  assert.match(shown, /target="_blank" rel="noreferrer noopener"/);
  assert.match(shown, /unverified lead/);
});

test("a fictional page cannot be opened", () => {
  const links = [link("form")];
  assert.doesNotMatch(
    html(<OfficialLinks links={links} dataset="synthetic" onPaper />),
    /href|example\.org/,
  );
  assert.equal(html(<ApplyLink links={links} dataset="synthetic" />), "");
});

test("a source is not offered as the place to apply", () => {
  const button = (kind: LinkKind) =>
    text(<ApplyLink links={[link("evidence"), link(kind)]} dataset="official" />);
  assert.equal(button("evidence"), "");
  assert.match(button("form"), /Open the application page/);
  assert.match(button("information"), /Read the official information/);
});

// What is blocked

const way = (more: Partial<UnavailableRoute> = {}): UnavailableRoute => ({
  route: "way",
  title: "Way A",
  office: "Office A",
  status: "excluded",
  rule_status: "draft",
  why_not: "Nobody has verified it yet.",
  item: "DOC_A",
  item_name: "Document A",
  is_lead: true,
  unknown_values: ["fee", "duration"],
  open_questions: ["Is a copy enough?"],
  links: [link("portal", { is_lead: true })],
  ...more,
});
const guidance = (more: Partial<Guidance> = {}): Guidance => ({
  item: "DOC_A",
  item_name: "Document A",
  kind: "unverified_rules",
  explanation: "We have no verified way.",
  next_steps: ["Confirm it with the office."],
  routes: [way()],
  ...more,
});
const card = (entry: Guidance) => (
  <GuidanceCard
    guidance={entry}
    unlock={{ sets: [["DOC_X"], ["DOC_Y", "DOC_Z"]], complete: true }}
    dataset="official"
    nameOf={String}
    onAnswer={none}
    onPlanAgain={none}
  />
);

test("a lead is marked, with what is unknown, and offers no action", () => {
  const shown = text(card(guidance()));
  assert.match(shown, /No verified rule yet/);
  assert.match(shown, /Way A Unverified lead/);
  assert.match(shown, /do not say the fee or how long it takes/);
  assert.match(shown, /Is a copy enough\?/);
  assert.match(shown, /DOC_Y and DOC_Z/);
  assert.doesNotMatch(html(card(guidance())), /<button/);
});

test("each reason for a block has its own words and its own way on", () => {
  const titles = (
    [
      "deadlock",
      "missing_prerequisite",
      "eligibility_unknown",
      "unverified_rules",
      "no_known_route",
      "refused",
      "not_eligible",
      "planner_limit",
    ] as const
  ).map((kind) => /^.*?Document A (.*?) We have/.exec(text(card(guidance({ kind }))))?.[1]);
  assert.equal(new Set(titles).size, 8);
  assert.equal(titles.filter((title) => title?.includes("deadlock")).length, 1);
  assert.match(text(card(guidance({ kind: "eligibility_unknown" }))), /Answer now/);
  assert.match(text(card(guidance({ kind: "planner_limit" }))), /Plan again/);
});

// On paper

const session = (response: PlanResponse, more: Partial<Session> = {}): Session => ({
  incident: "flood",
  scenario: { id: "flood", title: "Flood in Examplia" },
  response,
  latest: null,
  log: [],
  saved: null,
  ...more,
});
const paper = (entry: Session, isCopy = false) => (
  <PrintablePlan
    session={entry}
    printedAt={new Date(2026, 1, 1, 12)}
    isCopy={isCopy}
  />
);
const SAVED = {
  id: "0b9c5b1e-3a1e-4b0c-9a5e-0123456789ab",
  revision: 1,
  version: 1,
  updatedAt: "2027-01-01T10:00:00Z",
  expiresAt: "2027-02-01T10:00:00Z",
  check: {
    is_current: true,
    case_changed: false,
    rules_changed: false,
    verifications_changed: false,
    changed_routes: [],
    unusable_routes: [],
  },
  gone: false,
  changedElsewhere: false,
};

test("the paper has everything written out and nothing to click", () => {
  const response = startedReply();
  const shown = text(paper(session(response)));
  for (const step of response.result.plan!.steps) {
    assert.ok(shown.includes(step.title), step.title);
    assert.ok(shown.includes(step.office), step.office);
  }
  for (const expected of [
    /Printed on 1 February 2026/,
    /The rules are fictional/,
    /What you want to recover/,
    /At least 12 days/,
    /What to prepare Proof of loss/,
    /estimate/,
    /Nothing here is a promised date/,
    /Offices make the final decision/,
  ]) {
    assert.match(shown, expected);
  }
  assert.doesNotMatch(html(paper(session(response))), /<(button|details|summary)/);
});

test("the paper contains nothing that leads to the saved case", () => {
  const shown = html(paper(session(planReply(), { saved: SAVED })));
  assert.equal(shown.includes(SAVED.id), false);
  assert.doesNotMatch(shown, /sessions|cookie/i);
});

test("the paper says when it must not be followed", () => {
  const outdated = { ...SAVED, check: { ...SAVED.check, is_current: false } };
  assert.match(
    text(paper(session(planReply(), { saved: outdated }))),
    /out of date\. Do not follow it/,
  );
  assert.match(
    text(paper(session(planReply(), { saved: SAVED }), true)),
    /may not be the newest version/,
  );
  assert.doesNotMatch(
    text(paper(session(planReply(), { saved: SAVED }))),
    /out of date|newest version/,
  );
});

test("a blocked case is not printed as a plan, and leads show their address", () => {
  const response = planReply();
  Object.assign(response.result, {
    plan: null,
    outcome: "blocked",
    mode: "verified",
    dataset: "official",
    goals_blocked: response.result.goals,
  });
  response.checklist = { entries: [], blocked: [guidance()] };
  const shown = text(paper(session(response, { scenario: null })));
  assert.match(shown, /This is not a plan/);
  assert.match(shown, /no steps to follow yet/);
  assert.match(shown, /Blocked: not part of the plan/);
  assert.match(shown, /Unverified lead/);
  assert.match(shown, /https:\/\/example\.org\/portal/);
  assert.doesNotMatch(shown, /fictional/);
});

// The graph, the history and the store

test("the graph tells an application in progress from a document", () => {
  const node = startedReply().graph.nodes.find((entry) => entry.type === "route")!;
  const state = (status: string) => nodeState({ ...node, status });
  assert.deepEqual(state("in_progress"), {
    tone: "running",
    label: "Applied for, not here yet",
  });
  assert.equal(state("other_in_progress").tone, "unused");
});

test("the history says what was reported", () => {
  const nameOf = () => "Way A";
  assert.equal(eventText(STARTED, nameOf), "Applied: Way A");
  assert.equal(
    eventText({ ...STARTED, type: "progress_updated" }, nameOf),
    "Progress: Way A",
  );
  const stopped = { type: "application_stopped", route: ROUTE } as const;
  assert.equal(eventText({ ...stopped, by_mistake: false }, nameOf), "Stopped: Way A");
  assert.match(eventText({ ...stopped, by_mistake: true }, nameOf), /^Not applied after all/);
});

test("an event is offered only while it can still happen", () => {
  assert.equal(isUseful(STARTED, planReply()), true);
  assert.equal(isUseful(STARTED, startedReply()), false);
  const update: ReplanEvent = { ...STARTED, type: "progress_updated" };
  assert.equal(isUseful(update, planReply()), false);
  assert.equal(isUseful(update, startedReply()), true);
});

function setup(stored?: object) {
  const kept = new Map(
    stored ? [[STORAGE_KEY, JSON.stringify(stored)]] : [],
  );
  const sent: unknown[] = [];
  const client = {
    get: async () => ({ id: "flood", title: "Flood", ...pick(planReply()) }),
    plan: async (body: unknown) => {
      sent.push(body);
      return planReply();
    },
    replan: async (body: unknown) => {
      sent.push(body);
      return startedReply();
    },
  } as unknown as Api;
  const store = createSessionStore(client, () => ({
    getItem: (key) => kept.get(key) ?? null,
    setItem: (key, value) => void kept.set(key, value),
    removeItem: (key) => void kept.delete(key),
  }));
  store.subscribe(none);
  return { store, sent, kept };
}
const pick = ({ case: current, preferences }: PlanResponse) => ({
  case: current,
  preferences,
});

test("without saving, this tab remembers the progress, also after a reload", async () => {
  const { store, sent, kept } = setup();
  await store.loadScenario("flood");
  await store.confirm();
  assert.equal(await store.send(STARTED, "Applied"), true);
  assert.deepEqual((sent.at(-1) as { event: unknown }).event, STARTED);
  const again = setup(JSON.parse(kept.get(STORAGE_KEY)!)).store.getState();
  assert.equal(again.session!.response.case.in_progress.length, 1);
});

test("counting from today plans the same answers again", async () => {
  const { store, sent } = setup();
  await store.loadScenario("flood");
  await store.confirm();
  await store.send(STARTED, "Applied");
  const { case: current } = store.getState().session!.response;
  assert.equal(await store.remakePlan(), true);
  assert.deepEqual((sent.at(-1) as { case: unknown }).case, current);
  assert.equal(store.getState().session!.log.at(-1)!.label, "Made a new plan");
});

test("a tab from before the update still opens", () => {
  const old = structuredClone(planReply()) as unknown as Record<string, never>;
  for (const field of ["progress", "checklist", "counted_from"]) delete old[field];
  delete (old.case as Record<string, unknown>).in_progress;
  delete (old.board as Record<string, unknown>).in_progress;
  const { plan } = (old as unknown as PlanResponse).result;
  delete (plan as Partial<typeof plan & object>)!.open_ended;
  const draft = emptyDraft();
  delete (draft.case as Partial<typeof draft.case>).in_progress;
  const { store } = setup({
    draft,
    session: { incident: null, scenario: null, response: old, latest: null, log: [] },
  });
  const state = store.getState();
  assert.deepEqual(state.draft.case.in_progress, []);
  const { response } = state.session!;
  assert.deepEqual(response.progress, []);
  assert.match(text(board(response)), /Do now/);
  assert.match(text(checklist(response)), /no checklist yet/);
  assert.match(text(<Overview response={response} />), /13 days/);
});
