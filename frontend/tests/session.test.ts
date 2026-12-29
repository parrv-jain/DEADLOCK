import assert from "node:assert/strict";
import { test } from "node:test";

import { ApiError, api, type Api, type ApiProblem } from "@/lib/api/client";
import type { ReplanRequest, ScenarioDetail } from "@/lib/api/schema";
import {
  CONFIRM_STEP,
  createSessionStore,
  STORAGE_KEY,
  type ReplanEvent,
} from "@/lib/session";
import { planReply, replanReply } from "@/tests/fixtures";

const REFUSED: ReplanEvent = {
  type: "route_refused",
  route: "birth_record_express",
  paid_paise: null,
  visits: null,
  days: null,
};

function memory() {
  const saved = new Map<string, string>();
  return {
    saved,
    getItem: (key: string) => saved.get(key) ?? null,
    setItem: (key: string, value: string) => void saved.set(key, value),
    removeItem: (key: string) => void saved.delete(key),
  };
}

function setup(changes: Partial<Api> = {}) {
  const storage = memory();
  const { case: current, preferences } = planReply();
  const scenario = {
    id: "flood",
    title: "Flood",
    case: current,
    preferences,
  } as ScenarioDetail;
  const client = {
    get: async () => scenario,
    plan: async () => planReply(),
    replan: async () => replanReply(),
    ...changes,
  } as Api;
  const store = createSessionStore(client, () => storage);
  store.subscribe(() => {});
  return { store, storage };
}

async function planned(changes?: Partial<Api>) {
  const context = setup(changes);
  await context.store.loadScenario("flood");
  await context.store.confirm();
  return context;
}

test("loading a demonstration opens the check, without planning", async () => {
  let plans = 0;
  const { store } = setup({
    plan: async () => {
      plans += 1;
      return planReply();
    },
  });
  assert.equal(await store.loadScenario("flood"), true);
  const { draft, session } = store.getState();
  assert.equal(draft.step, CONFIRM_STEP);
  assert.equal(draft.case.mode, "demo");
  assert.equal(session, null);
  assert.equal(plans, 0);
});

test("an event is sent with the current case, and the returned case replaces it", async () => {
  const bodies: ReplanRequest[] = [];
  const { store } = await planned({
    replan: async (body) => {
      bodies.push(body);
      return replanReply();
    },
  });
  const before = store.getState().session!.response.case;
  assert.equal(await store.send(REFUSED, "Refused"), true);
  assert.deepEqual(bodies[0].case, before);
  assert.deepEqual(bodies[0].event, REFUSED);
  const { session } = store.getState();
  assert.deepEqual(session!.response.case, replanReply().case);
  assert.deepEqual(session!.latest!.changes, replanReply().changes);
  assert.equal(session!.log.length, 2);
  await store.send(REFUSED, "Again");
  assert.deepEqual(bodies[1].case, replanReply().case);
});

test("a failed update keeps the plan and says why", async () => {
  const problem: ApiProblem = {
    kind: "unreachable",
    message: "Not reachable",
    details: [],
  };
  const { store } = await planned({
    replan: async () => {
      throw new ApiError(problem);
    },
  });
  const before = store.getState().session;
  assert.equal(await store.send(REFUSED, "Refused"), false);
  assert.equal(store.getState().session, before);
  assert.deepEqual(store.getState().problem, problem);
  assert.equal(store.getState().pending, null);
});

test("a second click while waiting sends nothing", async () => {
  let calls = 0;
  let answer = () => {};
  const { store } = await planned({
    replan: () => {
      calls += 1;
      return new Promise((resolve) => {
        answer = () => resolve(replanReply());
      });
    },
  });
  const first = store.send(REFUSED, "Refused");
  assert.equal(await store.send(REFUSED, "Refused"), false);
  answer();
  assert.equal(await first, true);
  assert.equal(calls, 1);
});

test("starting over removes everything, even if a reply is still on its way", async () => {
  let answer = () => {};
  const { store, storage } = await planned({
    replan: () =>
      new Promise((resolve) => {
        answer = () => resolve(replanReply());
      }),
  });
  assert.ok(storage.saved.has(STORAGE_KEY));
  const late = store.send(REFUSED, "Refused");
  store.reset();
  answer();
  assert.equal(await late, false);
  assert.equal(store.getState().session, null);
  assert.equal(storage.saved.size, 0);
});

test("a reload restores the plan, and damaged storage is ignored", async () => {
  const { storage } = await planned();
  const client = api;
  const again = createSessionStore(client, () => storage);
  again.subscribe(() => {});
  assert.ok(again.getState().session);
  storage.setItem(STORAGE_KEY, "{not json");
  const fresh = createSessionStore(client, () => storage);
  fresh.subscribe(() => {});
  assert.equal(fresh.getState().session, null);
  assert.equal(fresh.getState().ready, true);
});

test("API failures become messages for people", async (t) => {
  const reply = (status: number, body: unknown) =>
    t.mock.method(globalThis, "fetch", async () => Response.json(body, { status }));
  const kindOf = async () => {
    try {
      await api.get("scenarios" as never);
    } catch (error) {
      assert.ok(error instanceof ApiError);
      return error.problem;
    }
    assert.fail("No error was raised");
  };
  reply(422, {
    error: {
      code: "invalid_case",
      message: "The case is not valid.",
      details: [{ field: "goals", message: "Unknown goal." }],
    },
  });
  const rejected = await kindOf();
  assert.equal(rejected.kind, "rejected");
  assert.match(rejected.details.join(), /Unknown goal/);
  reply(503, { error: { code: "busy", message: "Busy.", details: [] } });
  assert.equal((await kindOf()).kind, "busy");
  t.mock.method(globalThis, "fetch", async () => {
    throw new TypeError("fetch failed");
  });
  assert.equal((await kindOf()).kind, "unreachable");
  t.mock.method(globalThis, "fetch", async () => {
    throw new DOMException("late", "TimeoutError");
  });
  t.mock.method(AbortSignal, "timeout", () =>
    AbortSignal.abort(new DOMException("late", "TimeoutError")),
  );
  assert.equal((await kindOf()).kind, "timeout");
});
