import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { ExampleCards } from "@/components/example-cases";
import { Rules } from "@/components/rules/rule-browser";
import { RuleDetails } from "@/components/rules/rule-details";
import { api } from "@/lib/api/client";
import type {
  Catalogue,
  ExampleCaseList,
  RuleInfo,
  RuleList,
} from "@/lib/api/schema";
import {
  durationText,
  feeText,
  filterRules,
  NO_FILTER,
  stepMetrics,
  visitsText,
} from "@/lib/rules";
import { CONFIRM_STEP, createSessionStore } from "@/lib/session";
import { planReply } from "@/tests/fixtures";

const html = (element: ReactElement) => renderToStaticMarkup(element);
const text = (element: ReactElement) =>
  html(element)
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");

/** Made up. Only its shape is that of a real rule. */
function rule(id: string, changes: Partial<RuleInfo> = {}): RuleInfo {
  return {
    id,
    title: `Title ${id}`,
    obtains: "DOC_A",
    obtains_name: "Document A",
    jurisdiction: "national",
    office: "Office A",
    apply_by: ["online", "in_person"],
    application_url: "https://example.org/apply",
    application_page: "form",
    status: "draft",
    status_reason: null,
    usable_in_plans: false,
    verified_on: null,
    eligibility: [],
    requires: [],
    one_item_per_group: false,
    fee: null,
    duration: null,
    visits: null,
    instructions: [],
    limitations: [],
    conflicts: ["Two pages disagree."],
    review_notes: ["Read this twice."],
    open_questions: ["What does it cost?"],
    sources: [
      {
        url: "https://example.org/page",
        title: "Page",
        wording: "Quoted words",
        authority: "Authority A",
        section: "Question 5",
        supports: ["result", "fee"],
        published_on: null,
        accessed_on: "2026-01-02",
        checked_on: null,
      },
    ],
    ...changes,
  };
}

const RULES = [
  rule("a"),
  rule("b", { status: "review_ready", jurisdiction: "delhi" }),
  rule("c", { obtains: "DOC_B", obtains_name: "Document B" }),
];
const LISTING: RuleList = {
  mode: "verified",
  dataset: "official",
  scenario_id: null,
  as_of: "2026-01-02",
  notice: "Notice from the backend.",
  counts: {
    total: 3,
    verified: 0,
    draft: 2,
    review_ready: 1,
    stale: 0,
    rejected: 1,
  },
  rules: RULES,
  rejected: [
    rule("d", { status: "rejected", status_reason: "The office says no." }),
  ],
};
const CATALOGUE = {
  documents: [],
  evidence: [],
  questions: [],
  benefits: [],
} as unknown as Catalogue;

test("unknown is never shown as zero, and free is said to be free", () => {
  assert.equal(feeText(null), "Fee unknown");
  assert.equal(durationText(null), "Time unknown");
  assert.equal(visitsText(null), "Visits unknown");
  const fee = { paise: 0, lowest_paise: null, basis: "official", note: null };
  assert.equal(feeText(fee as RuleInfo["fee"]), "No fee");
  assert.equal(
    feeText({ ...fee, paise: 4000, lowest_paise: 3000 } as RuleInfo["fee"]),
    "₹30 to ₹40",
  );
});

test("a duration says at once, days, and whether the post is included", () => {
  const shown = (changes: object) =>
    durationText({
      days: 14,
      immediate: false,
      post: null,
      basis: "official",
      note: null,
      ...changes,
    } as RuleInfo["duration"]);
  assert.equal(shown({ days: 0, immediate: true }), "Immediate, on the same day");
  assert.equal(shown({}), "14 days");
  assert.equal(shown({ post: "included" }), "14 days, with the post");
  assert.equal(
    shown({ post: "extra", basis: "estimate" }),
    "14 days, plus the post (estimate)",
  );
});

test("a step with an immediate result and a fee range", () => {
  const { plan } = planReply().result;
  const step = {
    ...plan!.steps[0],
    is_immediate: true,
    fee_paise: 4000,
    fee_lowest_paise: 3000,
    fee_basis: "official" as const,
  };
  assert.deepEqual(stepMetrics(step).slice(0, 2), [
    "result at once",
    "₹30 to ₹40",
  ]);
});

test("rules can be filtered by document, area and status", () => {
  const ids = (changes: object) =>
    filterRules(RULES, { ...NO_FILTER, ...changes }).map(({ id }) => id);
  assert.deepEqual(ids({}), ["a", "b", "c"]);
  assert.deepEqual(ids({ document: "DOC_B" }), ["c"]);
  assert.deepEqual(ids({ jurisdiction: "delhi" }), ["b"]);
  assert.deepEqual(ids({ status: "draft", document: "DOC_A" }), ["a"]);
  // Every word counts, in any order: route "b", and the route of document "B".
  assert.deepEqual(ids({ search: " b  TITLE " }), ["b", "c"]);
  assert.deepEqual(ids({ search: "nothing like this" }), []);
  assert.deepEqual(ids({ category: "other" }), ["a", "b", "c"]);
  assert.deepEqual(ids({ category: "driving" }), []);
});

test("the rules page tells apart what is ready, unclear and ruled out", () => {
  const shown = text(<Rules listing={LISTING} catalogue={CATALOGUE} />);
  assert.match(shown, /None of the 3 real routes is verified yet/);
  assert.match(shown, /0 Verified .*1 Awaiting human review .*2 Unverified drafts .*1 Ruled out/);
  assert.match(shown, /not a government service/);
  assert.match(shown, /Looks like a way, but is not/);
  assert.match(shown, /The office says no\./);
  assert.match(shown, /Notice from the backend\./);
});

test("a rule shows its evidence and what is unclear", () => {
  const shown = text(<RuleDetails rule={RULES[1]} nameOf={String} />);
  for (const part of [
    "Fee unknown",
    "Apply online or in person",
    "Delhi only",
    "Authority A. Question 5",
    "Evidence for what you get and the fee",
    "Read on 2 January 2026",
    "Not checked by a person yet",
    "Two pages disagree.",
    "Read this twice.",
    "What does it cost?",
    "no person has confirmed it",
  ]) {
    assert.ok(shown.includes(part), part);
  }
  assert.match(
    html(<RuleDetails rule={RULES[1]} nameOf={String} />),
    /href="https:\/\/example.org\/page"[^>]*rel="noreferrer noopener"/,
  );
});

const { case: current, preferences } = planReply();
const EXAMPLES: ExampleCaseList = {
  notice: "Invented people, real rules.",
  examples: [
    {
      id: "someone",
      title: "Someone",
      description: "About them",
      incident: "fire",
      case: { ...current, mode: "verified", scenario_id: null },
      preferences,
    },
  ],
};

test("examples with real rules promise a plan only from verified rules", () => {
  const shown = text(
    <ExampleCards listing={EXAMPLES} busy={false} onOpen={() => {}} />,
  );
  assert.match(shown, /Invented people, real rules/);
  assert.match(shown, /Only rules that a person has verified make a plan/);
});

test("an example is opened for checking, as a case under the real rules", () => {
  const store = createSessionStore(api, () => null);
  store.loadExample(EXAMPLES.examples[0]);
  const { draft, session, description } = store.getState();
  assert.equal(draft.step, CONFIRM_STEP);
  assert.equal(draft.scenario, null);
  assert.equal(draft.case.mode, "verified");
  assert.equal(draft.incident, "fire");
  assert.equal(session, null);
  assert.equal(description, "");
});
