import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { CaseCards } from "@/components/cases/case-cards";
import {
  OutdatedPlan,
  SavedBar,
  SaveOffer,
  SaveTerms,
} from "@/components/plan/save-case";
import { HistoryList, OldPlan } from "@/components/plan/saved-history";
import { ApiError, api, type Api, type ApiProblem } from "@/lib/api/client";
import type {
  HistoryEntry,
  PlanResponse,
  RecordedEvent,
  SavedCase,
  SavedCaseSummary,
  SavedHistory,
  SavedPlanCheck,
} from "@/lib/api/schema";
import { caseTitle, eventText, outdatedReasons, progressText } from "@/lib/saved";
import {
  createSessionStore,
  emptyDraft,
  STORAGE_KEY,
  type ReplanEvent,
  type SavedRef,
} from "@/lib/session";
import { planReply, replanReply } from "@/tests/fixtures";

const ID = "0b9c5b1e-3a1e-4b0c-9a5e-0123456789ab";
const CURRENT: SavedPlanCheck = {
  is_current: true,
  case_changed: false,
  rules_changed: false,
  verifications_changed: false,
  changed_routes: [],
  unusable_routes: [],
};
const REFUSED: ReplanEvent = {
  type: "route_refused",
  route: "birth_record_express",
  paid_paise: null,
  visits: null,
  days: null,
};
const none = () => {};
const html = (element: ReactElement) => renderToStaticMarkup(element);
const text = (element: ReactElement) =>
  html(element)
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");

function savedCase(
  changes: Partial<SavedCase> = {},
  version = 1,
  check: Partial<SavedPlanCheck> = {},
  response: PlanResponse = planReply(),
): SavedCase {
  return {
    id: ID,
    mode: "demo",
    scenario_id: "flood",
    scenario_title: "Everything lost in a flood",
    incident: null,
    created_at: "2027-01-01T10:00:00Z",
    updated_at: "2027-01-02T10:00:00Z",
    expires_at: "2027-02-01T10:00:00Z",
    revision: version,
    case: response.case,
    preferences: response.preferences,
    plan: {
      version,
      created_at: "2027-01-02T10:00:00Z",
      rules_version: "abc123",
      response,
      check: { ...CURRENT, ...check },
    },
    ...changes,
  };
}

function recorded(version = 2): RecordedEvent {
  const { changes, previous, ...response } = replanReply();
  return {
    saved: savedCase({}, version, {}, response),
    event: REFUSED,
    previous,
    changes,
  };
}

function failure(kind: ApiProblem["kind"]) {
  return async (): Promise<never> => {
    throw new ApiError({ kind, message: `Failed: ${kind}`, details: [] });
  };
}

type SavedApi = Api["saved"];

function setup(saved: Partial<SavedApi> = {}, get?: (path: string) => unknown) {
  const kept = new Map<string, string>();
  const storage = {
    getItem: (key: string) => kept.get(key) ?? null,
    setItem: (key: string, value: string) => void kept.set(key, value),
    removeItem: (key: string) => void kept.delete(key),
  };
  const { case: current, preferences } = planReply();
  const client = {
    get: async (path: string) =>
      path.startsWith("sessions")
        ? (get?.(path) ?? savedCase())
        : { id: "flood", title: "Flood", case: current, preferences },
    plan: async () => planReply(),
    replan: async () => {
      throw new Error("A saved case must not use the stateless way");
    },
    saved: { save: async () => savedCase(), ...saved },
  } as unknown as Api;
  const store = createSessionStore(client, () => storage);
  store.subscribe(none);
  return { store, kept };
}

async function planned(...args: Parameters<typeof setup>) {
  const context = setup(...args);
  await context.store.loadScenario("flood");
  await context.store.confirm();
  return context;
}

async function opened(...args: Parameters<typeof setup>) {
  const context = await planned(...args);
  assert.equal(await context.store.saveCase(), true);
  return context;
}

// Saving

test("a plan is only saved when the user asks for it", async () => {
  let saves = 0;
  const { store } = await planned({
    save: async () => {
      saves += 1;
      return savedCase();
    },
  });
  assert.equal(saves, 0);
  assert.equal(store.getState().session!.saved, null);
  assert.equal(await store.saveCase(), true);
  assert.equal(saves, 1);
  const { saved } = store.getState().session!;
  assert.deepEqual([saved!.id, saved!.version], [ID, 1]);
  assert.equal(await store.saveCase(), false); // It is saved already.
  assert.equal(saves, 1);
});

test("nothing counts as saved before the server has confirmed it", async () => {
  let confirm = none;
  const { store } = await planned({
    save: () =>
      new Promise((resolve) => {
        confirm = () => resolve(savedCase());
      }),
  });
  const saving = store.saveCase();
  assert.equal(store.getState().pending, "Saving your case");
  assert.equal(store.getState().session!.saved, null);
  confirm();
  await saving;
  assert.ok(store.getState().session!.saved);
});

test("a failed save keeps the plan, says so, and repeats the same request", async () => {
  const ids: string[] = [];
  const { store } = await planned({
    save: async ({ request_id }) => {
      ids.push(request_id);
      if (ids.length === 1) return failure("unreachable")();
      return savedCase();
    },
  });
  const before = store.getState().session;
  assert.equal(await store.saveCase(), false);
  assert.equal(store.getState().session, before);
  assert.equal(store.getState().problem!.kind, "unreachable");
  assert.equal(await store.saveCase(), true);
  assert.equal(ids[0], ids[1]);
});

test("no secret is kept where scripts can read it", async () => {
  const { kept } = await opened();
  assert.deepEqual([...kept.keys()], [STORAGE_KEY]);
  assert.doesNotMatch(kept.get(STORAGE_KEY)!, /key|token|secret|cookie/i);
});

// Coming back

test("resuming restores answers, plan, preferences and past work", async () => {
  const saved = savedCase({ incident: "flood" }, 2, {}, recorded().saved.plan!.response);
  const { store } = setup({}, (path) => {
    assert.equal(path, `sessions/${ID}`);
    return saved;
  });
  assert.equal(await store.openSaved(ID), true);
  const { session, draft } = store.getState();
  assert.deepEqual(session!.response, saved.plan!.response);
  assert.equal(session!.incident, "flood");
  assert.equal(session!.scenario!.id, "flood");
  assert.equal(session!.latest, null);
  assert.deepEqual([session!.saved!.revision, session!.saved!.version], [2, 2]);
  assert.deepEqual(draft, emptyDraft()); // No questions are asked again.
});

test("a tab from before saving existed still opens its plan", () => {
  const { store, kept } = setup();
  const draft = { ...emptyDraft(), editing: undefined };
  const session = {
    incident: null,
    scenario: null,
    response: planReply(),
    latest: null,
    log: [],
  };
  kept.set(STORAGE_KEY, JSON.stringify({ draft, session }));
  const later = createSessionStore({} as Api, () => ({
    getItem: (key) => kept.get(key) ?? null,
    setItem: none,
    removeItem: none,
  }));
  later.subscribe(none);
  assert.equal(later.getState().session!.saved, null);
  assert.equal(later.getState().draft.editing, null);
  store.reset();
});

test("the copy in the tab catches up with another tab, and says so", async () => {
  let reply = savedCase();
  const { store } = await opened({}, () => reply);
  await store.refreshSaved(); // Just saved: nothing to ask.
  reply = savedCase({}, 3);
  await store.refreshSaved();
  const { saved } = store.getState().session!;
  assert.deepEqual([saved!.version, saved!.changedElsewhere], [3, true]);
});

test("coming back notices that the rules have changed since", async () => {
  const outdated = { is_current: false, rules_changed: true };
  const { store } = await opened({}, () => savedCase({}, 1, outdated));
  await store.refreshSaved(true);
  const { saved } = store.getState().session!;
  assert.deepEqual([saved!.version, saved!.changedElsewhere], [1, false]);
  assert.equal(saved!.check.is_current, false);
  assert.equal(await store.send(REFUSED, "Refused"), false);
});

test("without a connection the copy stays, and is not called deleted or unsaved", async () => {
  const { store } = await opened({}, () => {
    throw new ApiError({ kind: "unreachable", message: "Down", details: [] });
  });
  await store.refreshSaved(true);
  const { session, unchecked } = store.getState();
  assert.equal(unchecked!.message, "Down");
  assert.equal(session!.saved!.gone, false);
  assert.ok(session!.saved);
});

// Changing a saved case

test("an event is saved with the version that the user saw", async () => {
  const bodies: Parameters<SavedApi["record"]>[1][] = [];
  const { store } = await opened({
    record: async (id, body) => {
      assert.equal(id, ID);
      bodies.push(body);
      return recorded(bodies.length + 1);
    },
  });
  assert.equal(await store.send(REFUSED, "Refused"), true);
  const { session } = store.getState();
  assert.equal(bodies[0].based_on, 1);
  assert.equal(session!.saved!.version, 2);
  assert.deepEqual(session!.latest!.changes, replanReply().changes);
  await store.send(REFUSED, "Again");
  assert.equal(bodies[1].based_on, 2);
  assert.notEqual(bodies[0].request_id, bodies[1].request_id);
});

test("a change that could not be saved is not shown as done, and repeats safely", async () => {
  const ids: string[] = [];
  const { store } = await opened({
    record: async (_, { request_id }) => {
      ids.push(request_id);
      if (ids.length === 1) return failure("timeout")();
      return recorded();
    },
  });
  const before = store.getState().session;
  assert.equal(await store.send(REFUSED, "Refused"), false);
  assert.equal(store.getState().session, before); // Also still a saved case.
  assert.equal(await store.send(REFUSED, "Refused"), true);
  assert.equal(ids[0], ids[1]);
});

test("a conflict changes nothing until the user loads the newest version", async () => {
  const { store } = await opened(
    { record: failure("conflict") },
    () => savedCase({}, 5),
  );
  await store.send(REFUSED, "Refused");
  assert.equal(store.getState().problem!.kind, "conflict");
  assert.equal(store.getState().session!.saved!.version, 1);
  await store.openSaved(ID);
  assert.equal(store.getState().session!.saved!.version, 5);
  assert.equal(store.getState().problem, null);
});

test("a case that has gone stays visible, but nothing pretends to save it", async () => {
  let calls = 0;
  const { store } = await opened({
    record: async () => {
      calls += 1;
      return failure("gone")();
    },
  });
  await store.send(REFUSED, "Refused");
  const { session } = store.getState();
  assert.equal(session!.saved!.gone, true);
  assert.deepEqual(session!.response, planReply());
  await store.send(REFUSED, "Refused");
  assert.equal(calls, 1);
  store.keepInTab(); // Only the user decides this.
  assert.equal(store.getState().session!.saved, null);
});

test("an outdated plan accepts no events, and a new plan replaces it", async () => {
  let calls = 0;
  const outdated = { is_current: false, rules_changed: true };
  const { changes, previous } = replanReply();
  const { store } = await opened(
    {
      save: async () => savedCase({}, 1, outdated),
      record: async () => {
        calls += 1;
        return recorded();
      },
      plan: async () => savedCase({}, 2),
    },
    (path) => {
      assert.equal(path, `sessions/${ID}/plans/1`);
      return { comparison: { changes, previous } };
    },
  );
  assert.equal(await store.send(REFUSED, "Refused"), false);
  assert.equal(calls, 0);
  assert.equal(await store.remakePlan(), true);
  const { session } = store.getState();
  assert.equal(session!.saved!.check.is_current, true);
  assert.deepEqual(session!.latest!.changes, changes);
});

test("changed answers go to the saved case, then it is planned again", async () => {
  const calls: string[] = [];
  const { store } = await opened(
    {
      update: async (id, body) => {
        calls.push(`update ${id} ${body.based_on} ${body.preferences.objective}`);
        return savedCase({ revision: 2 }, 1, {
          is_current: false,
          case_changed: true,
        });
      },
      plan: async () => {
        calls.push("plan");
        return savedCase({}, 2);
      },
    },
    () => ({ comparison: null }),
  );
  store.editAnswers();
  assert.deepEqual(store.getState().draft.editing, {
    id: ID,
    revision: 1,
    gone: false,
  });
  store.updateDraft((draft) => ({
    ...draft,
    preferences: { ...draft.preferences, objective: "cheapest" },
  }));
  assert.equal(calls.length, 0);
  assert.equal(await store.confirm(), true);
  assert.deepEqual(calls, [`update ${ID} 1 cheapest`, "plan"]);
  assert.equal(store.getState().session!.saved!.version, 2);
  assert.equal(store.getState().draft.editing, null);
});

test("answers that were saved without a new plan say that the plan is out of date", async () => {
  const { store } = await opened({
    update: async () =>
      savedCase({ revision: 2 }, 1, { is_current: false, case_changed: true }),
    plan: failure("timeout"),
  });
  store.editAnswers();
  await store.confirm();
  const { session, problem } = store.getState();
  assert.equal(problem!.kind, "timeout");
  assert.equal(session!.saved!.check.is_current, false);
  assert.equal(session!.saved!.revision, 2);
});

test("answers survive a conflict while editing", async () => {
  const { store } = await opened({ update: failure("conflict") });
  store.editAnswers();
  const before = store.getState().draft;
  assert.equal(await store.confirm(), false);
  assert.deepEqual(store.getState().draft, before);
});

test("editing can be given up, and another case never overwrites the saved one", async () => {
  const { store } = await opened({ update: failure("server") });
  store.editAnswers();
  store.cancelEditing();
  assert.equal(store.getState().draft.editing, null);
  store.editAnswers();
  await store.loadScenario("flood");
  assert.equal(store.getState().draft.editing, null);
  assert.equal(await store.confirm(), true); // Without `update`.
  assert.equal(store.getState().session!.saved, null);
});

test("deleting also removes the copy in the tab, but only once it is confirmed", async () => {
  let works = false;
  const { store, kept } = await opened({
    remove: async () => (works ? null : failure("unreachable")()),
  });
  assert.equal(await store.deleteSaved(ID), false);
  assert.ok(store.getState().session);
  works = true;
  store.editAnswers();
  assert.equal(await store.deleteSaved(ID), true);
  assert.equal(store.getState().session, null);
  assert.equal(store.getState().draft.editing, null);
  assert.doesNotMatch(kept.get(STORAGE_KEY)!, new RegExp(ID));
});

// Requests

test("saved cases are reached through this website, everything else directly", async (t) => {
  const asked: [string, RequestInit][] = [];
  t.mock.method(globalThis, "fetch", async (url: string, init: RequestInit) => {
    asked.push([url, init]);
    return init.method === "DELETE"
      ? new Response(null, { status: 204 })
      : Response.json({});
  });
  await api.get("sessions");
  await api.saved.plan(ID);
  assert.equal(await api.saved.remove(ID), null);
  await api.get("scenarios");
  assert.deepEqual(
    asked.map(([url]) => url),
    [
      "/api/v1/sessions",
      `/api/v1/sessions/${ID}/plans`,
      `/api/v1/sessions/${ID}`,
      "http://127.0.0.1:8000/api/v1/scenarios",
    ],
  );
  assert.equal(asked.some(([, init]) => init.credentials === "include"), false);
});

test("the browser has its key before the case is sent", async (t) => {
  const asked: string[] = [];
  t.mock.method(globalThis, "fetch", async (url: string) => {
    asked.push(url);
    return url.endsWith("/key")
      ? new Response(null, { status: 204 })
      : Response.json(savedCase(), { status: 201 });
  });
  const { case: current, preferences } = planReply();
  await api.saved.save({ case: current, preferences, request_id: ID });
  assert.deepEqual(asked, ["/api/v1/sessions/key", "/api/v1/sessions"]);
});

test("problems with saved cases become messages for people", async (t) => {
  const replies: [number, string, ApiProblem["kind"]][] = [
    [401, "no_saved_cases", "gone"],
    [404, "saved_case_not_found", "gone"],
    [404, "saved_plan_not_found", "rejected"],
    [409, "saved_case_changed", "conflict"],
    [409, "saved_plan_outdated", "conflict"],
    [409, "too_many_saved_cases", "rejected"],
    [403, "origin_not_allowed", "rejected"],
    [503, "storage_unavailable", "unreachable"],
    [500, "storage_failed", "server"],
  ];
  for (const [status, code, kind] of replies) {
    const message = `Message for ${code}`;
    t.mock.method(globalThis, "fetch", async () =>
      Response.json({ error: { code, message, details: [] } }, { status }),
    );
    await assert.rejects(api.get("sessions"), ({ problem }: ApiError) => {
      assert.deepEqual([problem.kind, problem.message], [kind, message]);
      return true;
    });
  }
  // What the website answers while the planning service is not running.
  t.mock.method(
    globalThis,
    "fetch",
    async () => new Response("Internal Server Error", { status: 500 }),
  );
  await assert.rejects(api.get("sessions"), ({ problem }: ApiError) => {
    assert.equal(problem.kind, "unreachable");
    assert.match(problem.message, /not lost/);
    return true;
  });
});

// What is shown

function summary(changes: Partial<SavedCaseSummary> = {}): SavedCaseSummary {
  const goal = (name: string, state: "recovered" | "planned") => ({
    item: name,
    name,
    state,
  });
  return {
    id: ID,
    mode: "verified",
    scenario_title: null,
    incident: "flood",
    created_at: "2027-01-01T10:00:00Z",
    updated_at: "2027-01-02T10:00:00Z",
    expires_at: "2027-02-01T10:00:00Z",
    status: "under_way",
    goals: [
      goal("Paper A", "recovered"),
      goal("Paper B", "planned"),
      goal("Paper C", "planned"),
      goal("Paper D", "planned"),
    ],
    applications_done: 1,
    applications_in_progress: 0,
    steps_left: 2,
    days_left: 0,
    days_are_minimum: false,
    ...changes,
  };
}

test("a case is named after what it is for, never by the user", () => {
  assert.equal(
    caseTitle(summary()),
    "Recovery of Paper A, Paper B and 2 more",
  );
  assert.equal(
    caseTitle(summary({ goals: summary().goals.slice(0, 3) })),
    "Recovery of Paper A, Paper B and Paper C",
  );
  assert.equal(caseTitle(summary({ scenario_title: "A demo" })), "A demo");
});

test("progress leaves out what is unknown", () => {
  assert.match(progressText(summary()), /1 of 4 recovered, 2 steps left, /);
  const unknown = summary({ steps_left: null, days_left: null });
  assert.equal(
    progressText(unknown),
    "1 of 4 recovered, 1 application behind you",
  );
});

test("the list says what each case is and how it stands", () => {
  const list = (entry: SavedCaseSummary) =>
    text(
      <CaseCards
        cases={[entry]}
        openId={null}
        busy={false}
        onOpen={none}
        onDelete={none}
      />,
    );
  const own = list(summary());
  assert.match(own, /Under way/);
  assert.match(own, /After: flood/);
  assert.match(own, /Paper A: recovered/);
  assert.match(own, /Kept until/);
  assert.doesNotMatch(own, /fictional/);
  const demo = list(
    summary({ mode: "demo", scenario_title: "A demo", status: "needs_plan" }),
  );
  assert.match(demo, /Demonstration with fictional rules/);
  assert.match(demo, /Needs a new plan/);
});

test("saving is offered with its terms before anything is stored", () => {
  assert.match(
    text(<SaveOffer busy={false} onOpen={none} />),
    /only in this browser tab/,
  );
  const terms = text(<SaveTerms days={30} />);
  for (const part of [
    /What is stored/,
    /30 days/,
    /nobody can open the case again/,
    /another device/,
    /No name/,
    /cookie/,
  ]) {
    assert.match(terms, part);
  }
});

function bar(
  changes: Partial<SavedRef> = {},
  more: { saving?: string; unchecked?: ApiProblem } = {},
) {
  const saved: SavedRef = {
    id: ID,
    revision: 1,
    version: 1,
    updatedAt: "2027-01-02T10:00:00Z",
    expiresAt: "2027-02-01T10:00:00Z",
    check: CURRENT,
    gone: false,
    changedElsewhere: false,
    ...changes,
  };
  return text(
    <SavedBar
      saved={saved}
      saving={more.saving ?? null}
      unchecked={more.unchecked ?? null}
      onRetry={none}
      onDelete={none}
      onKeep={none}
    />,
  );
}

test("“Saved” is only shown when it is true", () => {
  assert.match(bar(), /Saved Last change/);
  assert.match(bar({ changedElsewhere: true }), /changed in another tab/);
  const saving = bar({}, { saving: "Saving this and updating your plan" });
  assert.doesNotMatch(saving, /\bSaved\b/);
  const offline = bar(
    {},
    { unchecked: { kind: "unreachable", message: "Not lost.", details: [] } },
  );
  assert.doesNotMatch(offline, /\bSaved\b/);
  assert.match(offline, /Copy in this tab/);
  assert.match(offline, /Try again/);
  const gone = bar({ gone: true });
  assert.doesNotMatch(gone, /\bSaved\b/);
  assert.match(gone, /can no longer be opened/);
  assert.match(gone, /Go on without saving/);
});

test("an outdated plan says why, and which steps are affected", () => {
  const check = {
    ...CURRENT,
    is_current: false,
    rules_changed: true,
    changed_routes: ["route_a", "route_b"],
    unusable_routes: ["route_b"],
  };
  const shown = text(
    <OutdatedPlan
      check={check}
      titleOf={(route) => `Title of ${route}`}
      busy={false}
      onRemake={none}
    />,
  );
  assert.match(shown, /Do not follow it/);
  assert.match(shown, /rules have changed/);
  assert.match(shown, /not be used any more: Title of route_b\./);
  assert.match(shown, /changed for: Title of route_a\./);
  assert.match(shown, /Make a new plan/);
  assert.equal(outdatedReasons(CURRENT).length, 0);
});

test("the history says what happened, when, and what it changed", () => {
  const response = planReply();
  const { changes } = replanReply();
  const entry = (more: Partial<HistoryEntry>): HistoryEntry => ({
    version: 1,
    created_at: "2027-01-01T10:00:00Z",
    cause: "first",
    event: null,
    outcome: "complete",
    headline: "The first headline",
    totals: response.result.plan!.totals,
    days_are_minimum: false,
    steps: 3,
    goals_planned: [],
    goals_blocked: [],
    changes: null,
    as_of: "2027-01-01",
    rules_version: "abc",
    rules_changed: false,
    is_newest: false,
    ...more,
  });
  const history: SavedHistory = {
    entries: [
      entry({
        version: 3,
        cause: "planned_again",
        rules_changed: true,
        is_newest: true,
        goals_blocked: ["PAPER"],
      }),
      entry({ version: 2, cause: "event", event: REFUSED, changes }),
      entry({}),
    ],
    names: { birth_record_express: "Express service", PAPER: "The paper" },
  };
  const markup = html(<HistoryList history={history} onView={none} />);
  const shown = text(<HistoryList history={history} onView={none} />);
  assert.match(shown, /Plan 3: Planned again with newer rules Current plan/);
  assert.match(shown, /Plan 2: Refused: Express service/);
  assert.match(shown, /Plan 1: First saved plan/);
  assert.match(shown, /On hold: The paper/);
  assert.match(shown, /different version of the rules/);
  assert.match(shown, /left: .* before, .* after/);
  // Only earlier plans can be viewed. The current one is already on the page.
  assert.deepEqual(markup.match(/View plan \d/g), ["View plan 2", "View plan 1"]);
});

test("every kind of event has words", () => {
  const nameOf = (id: string) => `<${id}>`;
  const events: [ReplanEvent, RegExp][] = [
    [REFUSED, /Refused: <birth/],
    [
      { ...REFUSED, type: "item_recovered", item: "A", route: null },
      /Recovered: <A>/,
    ],
    [{ type: "item_found", item: "A" }, /Now available: <A>/],
    [{ type: "fact_corrected", fact: "Q", value: false }, /<Q> No/],
    [{ type: "goals_changed", goals: ["A", "B"] }, /<A> and <B>/],
    [
      {
        type: "preferences_changed",
        preferences: { ...planReply().preferences, objective: "cheapest" },
      },
      /Lowest cost/,
    ],
  ];
  for (const [event, words] of events) assert.match(eventText(event, nameOf), words);
});

test("an earlier plan is clearly history, with results of the same day intact", () => {
  const { changes, previous } = replanReply();
  const response = planReply();
  const [first] = response.result.plan!.steps;
  first.duration_days = 0;
  first.is_immediate = true;
  const shown = text(
    <OldPlan
      chosen={{
        plan: { ...savedCase().plan!, response },
        is_newest: false,
        comparison: { changes, previous },
      }}
      current={planReply()}
    />,
  );
  assert.match(shown, /Earlier plan 1/);
  assert.match(shown, /This is history\. Do not follow it/);
  assert.match(shown, /at once/);
  assert.match(shown, /From this plan to your current one/);
  assert.doesNotMatch(shown, /Mark as recovered|Make a new plan/);
});
