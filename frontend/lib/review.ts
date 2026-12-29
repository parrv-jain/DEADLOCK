/**
 * What the user makes of the suggestions before they become answers. Pure functions.
 * Earlier answers always win until the user changes them here.
 */
import type {
  CaseState,
  ExtractResponse,
  Jurisdiction,
  Objective,
} from "@/lib/api/schema";
import type { Chosen, Draft, Incident } from "@/lib/session";

export type Review = {
  incident: Incident | null;
  area: Jurisdiction;
  objective: Objective;
  /** Everything that was mentioned. Null means that the user still has to say. */
  have: Record<string, boolean | null>;
  facts: Record<string, boolean | number | null>;
  goals: string[];
};

const unique = (values: string[]) => [...new Set(values)];

export function startReview(draft: Draft, found: ExtractResponse): Review {
  const { held, facts, goals } = draft.case;
  const decided = (what: Chosen) => draft.chosen.includes(what);

  const review: Review = {
    incident: draft.incident ?? found.incident?.value ?? null,
    area: decided("area")
      ? draft.case.jurisdiction
      : (found.jurisdiction?.value ?? draft.case.jurisdiction),
    objective: decided("objective")
      ? draft.preferences.objective
      : (found.preference?.value ?? draft.preferences.objective),
    have: {},
    facts: {},
    goals: [],
  };

  // Doubts first, so that a clear statement about the same thing replaces them.
  for (const doubt of found.ambiguities) {
    for (const id of doubt.items) review.have[id] = held.includes(id) || null;
    for (const id of doubt.facts) review.facts[id] = facts[id] ?? null;
  }
  for (const item of found.items) review.have[item.id] = item.status === "have";
  for (const fact of found.facts) review.facts[fact.id] = fact.value;
  for (const question of found.questions) {
    if (question.for_goals.length) review.facts[question.id] ??= null;
  }
  // Never settled by itself: the earlier answer stays, or the question stays open.
  for (const { subject, id } of found.contradictions) {
    if (subject === "item") review.have[id] = held.includes(id) || null;
    else review.facts[id] = facts[id] ?? null;
  }

  const stated = found.goals.filter((goal) => goal.basis === "stated");
  // Someone who names no goal most likely wants back what was lost. The user sees it ticked.
  const suggested = stated.length || goals.length ? stated : found.goals;
  review.goals = unique([...goals, ...suggested.map((goal) => goal.id)]);
  return review;
}

/** What the person would have if they accepted now. Whatever was not mentioned stays. */
export function heldAfter(current: CaseState, review: Review): string[] {
  const kept = current.held.filter((id) => !(id in review.have));
  const named = Object.keys(review.have).filter((id) => review.have[id]);
  return unique([...kept, ...named]);
}

export function applyReview(draft: Draft, review: Review): Draft {
  const held = heldAfter(draft.case, review);
  const facts = { ...draft.case.facts };
  for (const [id, value] of Object.entries(review.facts)) {
    if (value === null) delete facts[id];
    else facts[id] = value;
  }
  return {
    ...draft,
    method: "manual",
    incident: review.incident,
    case: {
      ...draft.case,
      jurisdiction: review.area,
      held,
      facts,
      goals: review.goals.filter((goal) => !held.includes(goal)),
    },
    preferences: { ...draft.preferences, objective: review.objective },
    chosen: ["area", "objective"],
  };
}

/** Contradictions and unclear statements that the user has not settled yet. */
export function openPoints(found: ExtractResponse, review: Review): string[] {
  const unsettled = (items: string[], facts: string[]) => [
    ...items.filter((id) => (review.have[id] ?? null) === null),
    ...facts.filter((id) => (review.facts[id] ?? null) === null),
  ];
  return unique([
    ...found.contradictions.flatMap(({ subject, id }) =>
      subject === "item" ? unsettled([id], []) : unsettled([], [id]),
    ),
    ...found.ambiguities.flatMap(({ items, facts }) => unsettled(items, facts)),
  ]);
}

/** The words that led to a suggestion, by ID. */
export function excerpts(found: ExtractResponse): Map<string, string[]> {
  const said = new Map<string, string[]>();
  const add = (id: string, text: string | null) => {
    if (text) said.set(id, unique([...(said.get(id) ?? []), text]));
  };
  for (const { id, excerpt } of [...found.items, ...found.facts])
    add(id, excerpt);
  for (const { id, excerpts: all } of found.contradictions) {
    all.forEach((text) => add(id, text));
  }
  for (const { items, facts, excerpt } of found.ambiguities) {
    [...items, ...facts].forEach((id) => add(id, excerpt));
  }
  return said;
}

/**
 * Looks like an ID, phone or account number. Only a hint while typing: the backend removes such
 * numbers as well, and neither finds everything.
 */
export function looksLikeNumber(text: string): boolean {
  return (
    /(?:\p{Nd}[\s\-./]*){9,}/u.test(text) ||
    /\b[a-z]{5}\d{4}[a-z]\b/i.test(text)
  );
}

/** Invented stories. Those for the demonstration use its invented documents. */
export const EXAMPLES: Record<
  "real" | "flood",
  { language: string; code: string; text: string }[]
> = {
  real: [
    {
      language: "English",
      code: "en",
      text: "The flood washed away my Aadhaar card and PAN card. I still have a photocopy of the Aadhaar, and I get its OTPs on my phone. I am 42 and live in Delhi. I want both cards back, as cheaply as possible.",
    },
    {
      language: "हिन्दी",
      code: "hi",
      text: "दिल्ली में बाढ़ में मेरा आधार कार्ड और पैन कार्ड बह गए। आधार की फोटोकॉपी मेरे पास है और उसका ओटीपी मेरे मोबाइल पर आता है। मेरी उम्र 42 साल है। मुझे दोनों कार्ड जल्दी वापस चाहिए।",
    },
    {
      language: "Hinglish",
      code: "hi-Latn",
      text: "Mera bag chori ho gaya, usme voter ID aur driving licence tha. FIR ki copy hai mere paas. Aadhaar card ghar par hai. Licence Delhi ka tha. Dono wapas chahiye, office ke chakkar kam ho.",
    },
  ],
  flood: [
    {
      language: "English",
      code: "en",
      text: "The flood destroyed my citizen card, birth record, bank booklet and travel permit. My neighbour signed a statement that I live here. I am 34. I need the citizen card and the travel permit as soon as possible.",
    },
    {
      language: "हिन्दी",
      code: "hi",
      text: "बाढ़ में मेरा सिटीज़न कार्ड, बर्थ रिकॉर्ड और ट्रैवल परमिट खराब हो गए। मेरे पड़ोसी ने लिखकर बयान दिया है। मेरी उम्र 34 साल है। मुझे सिटीज़न कार्ड और ट्रैवल परमिट जल्दी चाहिए।",
    },
    {
      language: "Hinglish",
      code: "hi-Latn",
      text: "Baadh mein mera citizen card, birth record aur bank booklet kharab ho gaye. Padosi ne statement sign karke diya hai. Main 34 saal ka hoon. Citizen card aur bank booklet jaldi chahiye.",
    },
  ],
};
