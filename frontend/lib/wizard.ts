/** Pure rules of the wizard: what may be continued, and how answers change the case. */
import type { CaseState, Catalogue } from "@/lib/api/schema";
import type { Chosen, Draft } from "@/lib/session";

export const STEPS = [
  "What happened",
  "What you have",
  "What you need",
  "What matters",
  "Check",
] as const;

export function toggle(values: string[], value: string): string[] {
  return values.includes(value)
    ? values.filter((entry) => entry !== value)
    : [...values, value];
}

/** Remembers that an answer with a default value is really the user's own. */
export function choose(draft: Draft, what: Chosen): Chosen[] {
  return draft.chosen.includes(what) ? draft.chosen : [...draft.chosen, what];
}

/** Something the person has cannot be a goal as well. */
export function setHeld(current: CaseState, item: string): CaseState {
  const held = toggle(current.held, item);
  return {
    ...current,
    held,
    goals: current.goals.filter((goal) => !held.includes(goal)),
  };
}

export function setFact(
  current: CaseState,
  fact: string,
  value: boolean | number | null,
): CaseState {
  const facts = { ...current.facts };
  if (value === null) delete facts[fact];
  else facts[fact] = value;
  return { ...current, facts };
}

/** Why a step cannot be finished yet, or null. */
export function stepProblem(step: number, draft: Draft): string | null {
  const { goals } = draft.case;
  const { objective, weights } = draft.preferences;
  if (step === 0 && !draft.scenario && !draft.incident) {
    return "Choose what happened. If nothing fits, choose “Something else”.";
  }
  if (step === 2 && goals.length === 0) {
    return "Choose at least one document to recover.";
  }
  if (
    step === 3 &&
    objective === "balanced" &&
    !(weights.time || weights.cost || weights.visits)
  ) {
    return "Give at least one of time, cost and visits some weight.";
  }
  return null;
}

/** The first step that still needs something, or null if the case can be sent. */
export function firstOpenStep(draft: Draft): number | null {
  const step = STEPS.findIndex((_, index) => stepProblem(index, draft));
  return step === -1 ? null : step;
}

/** Answers for another catalogue would be rejected by the API, so they are left out. */
export function fitsCatalogue(draft: Draft, catalogue: Catalogue): boolean {
  const known = new Set(
    [
      ...catalogue.documents,
      ...catalogue.evidence,
      ...catalogue.questions,
      ...catalogue.benefits,
    ].map((item) => item.id),
  );
  const { held, goals, facts } = draft.case;
  return [...held, ...goals, ...Object.keys(facts)].every((id) =>
    known.has(id),
  );
}
