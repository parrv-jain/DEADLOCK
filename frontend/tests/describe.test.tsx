/** From a description to confirmed answers. The backend's reply is the recorded example. */
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ComponentProps, ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { DescribeForm } from "@/components/describe/describe-form";
import { MethodPicker } from "@/components/describe/method-picker";
import { ReviewPanel } from "@/components/describe/review-panel";
import { ApiError, api, type Api, type ApiProblem } from "@/lib/api/client";
import type {
  Catalogue,
  CatalogueItem,
  ExtractRequest,
  ExtractResponse,
  ScenarioDetail,
} from "@/lib/api/schema";
import {
  applyReview,
  EXAMPLES,
  excerpts,
  looksLikeNumber,
  openPoints,
  startReview,
} from "@/lib/review";
import {
  CONFIRM_STEP,
  createSessionStore,
  emptyDraft,
  STORAGE_KEY,
  type Draft,
} from "@/lib/session";
import { extractReply, planReply } from "@/tests/fixtures";

const STORY = "A flood took my citizen card";
const none = () => {};
const html = (element: ReactElement) => renderToStaticMarkup(element);
const text = (element: ReactElement) =>
  html(element)
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");

function flood(changes: Partial<Draft["case"]> = {}): Draft {
  const draft = emptyDraft();
  return {
    ...draft,
    method: "describe",
    scenario: { id: "flood", title: "Flood" },
    case: { ...draft.case, mode: "demo", scenario_id: "flood", ...changes },
  };
}

const conflict = (
  subject: "item" | "fact",
  id: string,
  confirmed: boolean | number | null,
): ExtractResponse["contradictions"][number] => ({
  subject,
  id,
  name: id,
  reason: confirmed === null ? "said_both" : "differs_from_confirmed",
  message: `Which is right: ${id}?`,
  excerpts: ["one thing", "another thing"],
  confirmed,
  stated: null,
});

// Pure logic

test("suggestions are only offered, with what the user said", () => {
  const found = extractReply();
  const draft = flood();
  const review = startReview(draft, found);
  assert.equal(review.incident, "flood");
  assert.deepEqual(review.have, {
    EX_BIRTH_RECORD: false,
    EX_CITIZEN_CARD: false,
    EX_NEIGHBOUR_STATEMENT: true,
  });
  // The birth record was only lost. The citizen card was asked for.
  assert.deepEqual(review.goals, ["EX_CITIZEN_CARD"]);
  assert.equal(review.facts.EX_BIRTH_REGISTERED, null);
  assert.deepEqual(draft, flood(), "the draft was changed");
  assert.deepEqual(excerpts(found).get("EX_NEIGHBOUR_STATEMENT"), [
    "My neighbour signed a statement for me",
  ]);
});

test("without a stated goal, what was lost is ticked", () => {
  const found = extractReply();
  found.goals = found.goals.map((goal) => ({ ...goal, basis: "lost" }));
  assert.deepEqual(startReview(flood(), found).goals, [
    "EX_BIRTH_RECORD",
    "EX_CITIZEN_CARD",
  ]);
  assert.deepEqual(
    startReview(flood({ goals: ["EX_BANK_BOOKLET"] }), found).goals,
    ["EX_BANK_BOOKLET"],
  );
});

test("earlier answers stay until the user changes them", () => {
  const found = extractReply();
  found.items = [];
  found.contradictions = [
    conflict("item", "EX_BANK_BOOKLET", true),
    conflict("fact", "EX_AGE_YEARS", 34),
  ];
  const draft: Draft = {
    ...flood({
      held: ["EX_BANK_BOOKLET", "EX_LOSS_REPORT"],
      facts: { EX_AGE_YEARS: 34 },
    }),
    incident: "theft",
    chosen: ["objective"],
    preferences: { ...emptyDraft().preferences, objective: "cheapest" },
  };
  const review = startReview(draft, found);
  assert.equal(review.incident, "theft");
  assert.equal(review.objective, "cheapest");
  const same = applyReview(draft, review);
  assert.deepEqual(same.case.held.sort(), [
    "EX_BANK_BOOKLET",
    "EX_LOSS_REPORT",
  ]);
  assert.deepEqual(same.case.facts, { EX_AGE_YEARS: 34 });

  const changed = applyReview(draft, {
    ...review,
    have: { EX_BANK_BOOKLET: false },
    facts: { EX_AGE_YEARS: 40 },
  });
  assert.deepEqual(changed.case.held, ["EX_LOSS_REPORT"]);
  assert.deepEqual(changed.case.facts, { EX_AGE_YEARS: 40 });
});

test("a preference and place that were never chosen can be suggested", () => {
  const found = extractReply();
  found.preference = { value: "fewest_visits", excerpt: "cannot walk far" };
  found.jurisdiction = { value: "national", excerpt: "in Pune" };
  const fresh = startReview(emptyDraft(), found);
  assert.equal(fresh.objective, "fewest_visits");
  assert.equal(fresh.area, "national");
  const decided = startReview({ ...emptyDraft(), chosen: ["area"] }, found);
  assert.equal(decided.area, "delhi");
});

test("a contradiction stays open until it is settled", () => {
  const found = extractReply();
  found.items = found.items.filter((item) => item.id !== "EX_CITIZEN_CARD");
  found.contradictions = [conflict("item", "EX_CITIZEN_CARD", null)];
  const review = startReview(flood(), found);
  assert.deepEqual(openPoints(found, review), ["EX_CITIZEN_CARD"]);
  assert.ok(
    !applyReview(flood(), review).case.held.includes("EX_CITIZEN_CARD"),
  );

  review.have.EX_CITIZEN_CARD = true;
  assert.deepEqual(openPoints(found, review), []);
  const settled = applyReview(flood(), review).case;
  assert.ok(settled.held.includes("EX_CITIZEN_CARD"));
  assert.ok(!settled.goals.includes("EX_CITIZEN_CARD"), "held and a goal");
});

test("unclear statements are open, and never count as yes", () => {
  const found = extractReply();
  found.items = [];
  found.ambiguities = [
    {
      reason: "unclear",
      message: "Which of these?",
      excerpt: "some paper",
      items: ["EX_BANK_BOOKLET"],
      facts: ["EX_BIRTH_REGISTERED"],
    },
  ];
  const review = startReview(flood(), found);
  assert.deepEqual(openPoints(found, review), [
    "EX_BANK_BOOKLET",
    "EX_BIRTH_REGISTERED",
  ]);
  const after = applyReview(flood(), review).case;
  assert.deepEqual([after.held, after.facts], [[], {}]);
});

test("numbers that look like an ID are noticed while typing", () => {
  for (const risky of [
    "My Aadhaar is 1234 5678 9012",
    "आधार १२३४ ५६७८ ९०१२",
    "PAN abcde1234f",
    "call 98765-43210",
  ]) {
    assert.ok(looksLikeNumber(risky), risky);
  }
  const examples = [...EXAMPLES.real, ...EXAMPLES.flood];
  for (const fine of [
    "I am 42, it was in 2019",
    ...examples.map((e) => e.text),
  ]) {
    assert.ok(!looksLikeNumber(fine), fine);
  }
});

// The store

function memory() {
  const saved = new Map<string, string>();
  return {
    saved,
    getItem: (key: string) => saved.get(key) ?? null,
    setItem: (key: string, value: string) => void saved.set(key, value),
    removeItem: (key: string) => void saved.delete(key),
  };
}

function setup(extract: Api["extract"] = async () => extractReply()) {
  const calls = { plan: 0, extract: [] as ExtractRequest[] };
  const { case: current, preferences } = planReply();
  const client = {
    get: async () =>
      ({
        id: "flood",
        title: "Flood",
        case: current,
        preferences,
      }) as ScenarioDetail,
    plan: async () => {
      calls.plan += 1;
      return planReply();
    },
    extract: (body: ExtractRequest) => {
      calls.extract.push(body);
      return extract(body);
    },
  } as unknown as Api;
  const storage = memory();
  const store = createSessionStore(client, () => storage);
  store.subscribe(none);
  return { store, storage, calls };
}

async function describing(extract?: Api["extract"]) {
  const context = setup(extract);
  await context.store.loadScenario("flood", true);
  context.store.setDescription(STORY);
  return context;
}

test("describing a demonstration starts with an empty case", async () => {
  const { store } = await describing();
  const { draft } = store.getState();
  assert.equal(draft.step, 0);
  assert.equal(draft.method, "describe");
  assert.equal(draft.case.scenario_id, "flood");
  assert.deepEqual(
    [draft.case.held, draft.case.facts, draft.case.goals],
    [[], {}, []],
  );
});

test("from the text to a plan, nothing is planned without two confirmations", async () => {
  const { store, calls } = await describing();
  const before = store.getState().draft;
  assert.ok(await store.readDescription());
  assert.deepEqual(calls.extract, [{ description: STORY, case: before.case }]);
  assert.equal(store.getState().draft, before, "the draft changed by itself");
  assert.equal(store.getState().session, null);

  store.changeReview((review) => ({
    ...review,
    facts: { ...review.facts, EX_BIRTH_REGISTERED: true },
  }));
  store.acceptReading();
  const { draft, reading, description, session } = store.getState();
  assert.equal(draft.step, CONFIRM_STEP);
  assert.deepEqual(draft.case.facts, { EX_BIRTH_REGISTERED: true });
  assert.deepEqual(draft.case.held, ["EX_NEIGHBOUR_STATEMENT"]);
  assert.deepEqual([reading, description, session], [null, "", null]);
  assert.equal(calls.plan, 0);

  await store.confirm();
  assert.equal(calls.plan, 1);
});

test("the text and its suggestions are never written to storage", async () => {
  const { store, storage } = await describing();
  await store.readDescription();
  store.changeReview((review) => ({ ...review, incident: "fire" }));
  const saved = () => [...storage.saved.values()].join();
  assert.doesNotMatch(saved(), /flood took|neighbour signed|destroyed/);
  store.acceptReading();
  assert.ok(storage.saved.has(STORAGE_KEY));
  assert.doesNotMatch(saved(), /flood took|neighbour signed|destroyed|excerpt/);
});

test("a failure keeps the text and the answers, and can be repeated", async () => {
  const problem: ApiProblem = {
    kind: "timeout",
    message: "The AI service took too long to answer.",
    details: [],
  };
  let failing = true;
  const { store, calls } = await describing(async () => {
    if (failing) throw new ApiError(problem);
    return extractReply();
  });
  const { draft } = store.getState();
  assert.equal(await store.readDescription(), false);
  const failed = store.getState();
  assert.deepEqual(failed.problem, problem);
  assert.deepEqual([failed.description, failed.draft], [STORY, draft]);
  failing = false;
  assert.ok(await store.readDescription());
  assert.equal(store.getState().problem, null);
  assert.equal(calls.extract.length, 2);
});

test("a second click sends nothing, and a stopped request is forgotten", async () => {
  let reply: (value: ExtractResponse) => void = none;
  const { store, calls } = await describing(
    () => new Promise((resolve) => (reply = resolve)),
  );
  const first = store.readDescription();
  assert.ok(store.getState().pending);
  assert.equal(await store.readDescription(), false);
  assert.equal(calls.extract.length, 1);

  store.stopReading();
  assert.equal(store.getState().pending, null);
  reply(extractReply());
  assert.equal(await first, false);
  assert.equal(store.getState().reading, null);
  assert.equal(store.getState().description, STORY);
});

test("an empty text sends nothing", async () => {
  const { store, calls } = await describing();
  store.setDescription("   ");
  assert.equal(await store.readDescription(), false);
  assert.equal(calls.extract.length, 0);
});

test("suggestions of a demonstration never reach another case", async () => {
  const { store } = await describing();
  await store.readDescription();
  store.startOwnCase();
  assert.deepEqual(
    [store.getState().reading, store.getState().description],
    [null, ""],
  );
  store.acceptReading();
  assert.deepEqual(store.getState().draft, emptyDraft());

  // Even if a reply for other rules arrived.
  store.setDescription(STORY);
  await store.readDescription();
  store.acceptReading();
  assert.deepEqual(store.getState().draft, emptyDraft());
});

test("answers saved before this version still open", () => {
  const { method, chosen, ...old } = { ...emptyDraft(), step: 2 };
  assert.deepEqual([method, chosen], [null, []]);
  const storage = memory();
  storage.setItem(STORAGE_KEY, JSON.stringify({ draft: old, session: null }));
  const store = createSessionStore(api, () => storage);
  store.subscribe(none);
  assert.deepEqual(store.getState().draft, { ...emptyDraft(), step: 2 });
});

test("AI failures become messages for people", async (t) => {
  const replies: [number, string, ApiProblem["kind"]][] = [
    [503, "ai_not_available", "busy"],
    [503, "ai_unavailable", "busy"],
    [429, "ai_rate_limited", "busy"],
    [429, "ai_quota_reached", "busy"],
    [504, "ai_timeout", "timeout"],
    [502, "ai_invalid_answer", "server"],
    [422, "ai_refused", "rejected"],
  ];
  for (const [status, code, kind] of replies) {
    const message = `Message for ${code}`;
    t.mock.method(globalThis, "fetch", async () =>
      Response.json({ error: { code, message, details: [] } }, { status }),
    );
    await assert.rejects(
      api.extract({ description: STORY, case: emptyDraft().case }),
      (error: ApiError) => {
        assert.deepEqual(
          [error.problem.kind, error.problem.message],
          [kind, message],
        );
        return true;
      },
    );
  }
});

// What is shown

test("without AI only the manual way can be chosen", () => {
  const off = html(
    <MethodPicker
      method="describe"
      help={{ available: false }}
      onPick={none}
    />,
  );
  assert.match(off, /AI help is not available/);
  assert.match(off, /The plan is exactly the same/);
  const [describe, manual] = off.match(/<input[^>]*>/g)!;
  assert.match(describe, / disabled=""/);
  assert.doesNotMatch(describe, / checked=""/);
  assert.match(manual, / checked=""/);

  const on = html(
    <MethodPicker method={null} help={{ available: true }} onPick={none} />,
  );
  assert.doesNotMatch(on, / disabled=""| checked=""|not available/);
});

test("a real case is entered manually while only demonstrations may be described", () => {
  const shown = html(
    <MethodPicker
      method="manual"
      help={{ available: false, demonstrationOnly: true }}
      onPick={none}
    />,
  );
  assert.match(shown, /only open for the demonstration/);
  assert.match(shown, /do not describe a real case/);
  const [describe, manual] = shown.match(/<input[^>]*>/g)!;
  assert.match(describe, / disabled=""/);
  assert.match(manual, / checked=""/);
});

test("a demonstration asks for an invented story", () => {
  const words = /Write an invented story only, nothing about real people/;
  assert.match(text(form({ fictional: true })), words);
  assert.doesNotMatch(text(form()), words);
});

const form = (changes: Partial<ComponentProps<typeof DescribeForm>> = {}) => (
  <DescribeForm
    text=""
    status={{ provider: "Google Gemini", max_description_characters: 100 }}
    fictional={false}
    examples={EXAMPLES.real}
    busy={false}
    problem={null}
    onChange={none}
    onSend={none}
    onStop={none}
    onManual={none}
    {...changes}
  />
);
const submit = (element: ReactElement) =>
  html(element).match(/<button[^>]*type="submit"[^>]*>/)?.[0];

test("the warning stands before the button, and names the provider", () => {
  const shown = text(form());
  assert.match(
    shown,
    /AI helps understand your situation\. Recovery plans are generated using the deterministic recovery engine, not invented by AI\./,
  );
  assert.match(shown, /Google Gemini , an external AI service/);
  assert.match(shown, /does not catch everything/);
  assert.ok(
    shown.indexOf("Never write Aadhaar") <
      shown.indexOf("Analyse My Situation"),
  );
  for (const language of ["English", "हिन्दी", "Hinglish"]) {
    assert.ok(shown.includes(language));
  }
});

test("the text is checked before it can be sent", () => {
  assert.match(submit(form())!, / disabled=""/);
  assert.match(submit(form({ text: "  " }))!, / disabled=""/);
  assert.doesNotMatch(submit(form({ text: STORY }))!, / disabled=""/);
  const long = form({ text: "a".repeat(101) });
  assert.match(submit(long)!, / disabled=""/);
  assert.match(text(long), /101 of 100 characters\. Please shorten/);
  assert.match(text(form({ text: "1234 5678 9012" })), /looks like an ID/);
});

test("waiting is announced and can be stopped", () => {
  const busy = form({ text: STORY, busy: true });
  assert.match(html(busy), /role="status"/);
  assert.match(text(busy), /Reading your description.*Stop/);
  assert.equal(submit(busy), undefined);
  assert.match(text(busy), /Enter details manually instead/);
});

test("after a failure there are two ways on", () => {
  const problem: ApiProblem = {
    kind: "busy",
    message: "AI help has reached its limit for now.",
    details: [],
  };
  const shown = form({ text: STORY, problem });
  assert.match(html(shown), /role="alert"/);
  assert.match(text(shown), /reached its limit.*still here.*Try again/);
  assert.match(text(shown), /Enter details manually instead/);
  assert.ok(html(shown).includes(STORY));
});

const item = (
  id: string,
  kind: CatalogueItem["kind"],
  answer: CatalogueItem["answer"] = null,
): CatalogueItem => ({
  id,
  name: `Name of ${id}`,
  description: null,
  kind,
  form: kind === "document" ? "original" : null,
  answer,
  is_goal: kind === "document",
  verified_routes: 1,
  unverified_routes: 0,
});
const CATALOGUE = {
  documents: ["EX_BIRTH_RECORD", "EX_CITIZEN_CARD", "EX_BANK_BOOKLET"].map(
    (id) => item(id, "document"),
  ),
  evidence: [item("EX_NEIGHBOUR_STATEMENT", "evidence")],
  questions: [
    item("EX_BIRTH_REGISTERED", "fact", "yes_no"),
    item("EX_AGE_YEARS", "fact", "number"),
  ],
  benefits: [] as CatalogueItem[],
} as Catalogue;
const panel = (found: ExtractResponse, draft = flood()) => (
  <ReviewPanel
    found={found}
    review={startReview(draft, found)}
    current={draft.case}
    catalogue={CATALOGUE}
    onChange={none}
    onAccept={none}
    onBack={none}
    onManual={none}
  />
);

test("the preview marks suggestions, shows the user's words and says what follows", () => {
  const shown = text(panel(extractReply()));
  assert.match(shown, /suggestions from your description, not answers yet/);
  assert.match(
    shown,
    /Name of EX_NEIGHBOUR_STATEMENT Suggested, please check My neighbour signed/,
  );
  assert.match(shown, /You asked for this I need a new citizen card/);
  assert.match(shown, /You lost this/);
  assert.match(shown, /Name of EX_BIRTH_REGISTERED Not answered yet/);
  assert.match(shown, /Nothing is planned yet/);
  // Every suggestion can be changed.
  const inputs = html(panel(extractReply())).match(/<input[^>]*>/g)!;
  assert.ok(inputs.every((input) => !input.includes(" disabled=")));
});

test("contradictions, doubts and warnings are shown in words", () => {
  const found = extractReply();
  found.contradictions = [conflict("fact", "EX_AGE_YEARS", 34)];
  found.ambiguities = [
    {
      reason: "unclear",
      message: "This does not say which documents you mean.",
      excerpt: "everything is gone",
      items: [],
      facts: [],
    },
  ];
  found.warnings = [{ code: "not_covered", message: "Not on our list: “X”" }];
  const shown = text(panel(found, flood({ facts: { EX_AGE_YEARS: 34 } })));
  assert.match(shown, /Does not fit together Which is right: EX_AGE_YEARS\?/);
  assert.match(shown, /Your earlier answer was “ ?34 ?”\. It stays unless/);
  assert.match(shown, /everything is gone/);
  assert.match(shown, /Not on our list/);
  assert.doesNotMatch(shown, /need your decision/);

  found.contradictions = [conflict("fact", "EX_AGE_YEARS", null)];
  assert.match(text(panel(found)), /1 point needs your decision/);
});

test("questions are also shown in the language of the description", () => {
  const found = extractReply();
  found.language = "hi";
  found.questions[0].question_translated = "क्या जन्म पंजीकृत है?";
  const shown = html(panel(found));
  assert.match(shown, /<span class="block" lang="hi">क्या जन्म पंजीकृत है\?/);
  assert.match(shown, /Name of EX_BIRTH_REGISTERED/);
});

test("no page contains a key or talks to the provider", () => {
  const everything = [form(), panel(extractReply())].map(html).join();
  assert.doesNotMatch(everything, /GEMINI_|AIza|googleapis/);
});
