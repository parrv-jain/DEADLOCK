/** Plain words for the API's values. The Record types make a missing value a compile error. */
import type {
  Answer,
  ApplyBy,
  BlockReason,
  CycleStatus,
  Exclusion,
  ItemStatus,
  Objective,
  Outcome,
  RemovalReason,
  RuleStatus,
  SolverStatus,
  Supports,
} from "@/lib/api/schema";
import type { Incident } from "@/lib/session";

export const INCIDENTS: Record<Incident, { title: string; text: string }> = {
  flood: { title: "Flood", text: "Water damaged or washed away your papers." },
  fire: { title: "Fire", text: "Papers were burnt or damaged by smoke." },
  theft: { title: "Theft", text: "Papers were stolen, for example with a bag." },
  other: { title: "Something else", text: "Papers were lost in another way." },
};

export const OBJECTIVES: Record<Objective, { title: string; text: string }> = {
  fastest: {
    title: "Fastest recovery",
    text: "Have everything back as early as possible.",
  },
  cheapest: {
    title: "Lowest cost",
    text: "Pay as little in fees as possible, even if it takes longer.",
  },
  fewest_visits: {
    title: "Fewest office visits",
    text: "Go to an office in person as rarely as possible.",
  },
  balanced: {
    title: "Balanced",
    text: "Weigh time, cost and visits against each other.",
  },
};

export type Tone = "good" | "pending" | "blocked" | "deadlock" | "neutral";

export const OUTCOMES: Record<Outcome, { title: string; tone: Tone }> = {
  complete: { title: "Everything can be recovered", tone: "good" },
  partial: { title: "Part of it can be recovered", tone: "pending" },
  blocked: { title: "No plan is possible yet", tone: "blocked" },
  nothing_to_do: { title: "You have everything you asked for", tone: "good" },
  time_limit: { title: "No plan found in time", tone: "pending" },
  failed: { title: "No plan can be shown", tone: "blocked" },
};

export const SOLVER: Record<SolverStatus, { title: string; text: string }> = {
  optimal: {
    title: "Proven best",
    text: "No other plan does better on your preference, given these rules.",
  },
  feasible: {
    title: "Valid, not proven best",
    text: "The time limit was reached. A better plan may exist.",
  },
  infeasible: { title: "No valid plan", text: "The solver found no plan." },
  unknown: {
    title: "Out of time",
    text: "The solver ran out of time. This does not mean that recovery is impossible.",
  },
  model_invalid: { title: "Solver error", text: "No result is available." },
};

export const REASONS: Record<BlockReason, { title: string; text: string }> = {
  circular: {
    title: "Genuine deadlock",
    text: "Each document in a loop needs another one from the same loop. Nothing outside the loop would open it.",
  },
  missing_prerequisite: {
    title: "Something is missing",
    text: "There is a way, but it needs something you do not have yet. This is not a deadlock.",
  },
  eligibility_unknown: {
    title: "A question is open",
    text: "An answer decides whether a route applies to you.",
  },
  not_eligible: {
    title: "No route applies to you",
    text: "Your answers rule out every route we know.",
  },
  route_refused: {
    title: "Every route was refused",
    text: "All routes that apply to you have been refused.",
  },
  no_verified_route: {
    title: "No verified rule yet",
    text: "We only have leads that nobody has verified. This is a gap in our data, not proof that recovery is impossible.",
  },
  no_known_route: {
    title: "No rule in our data",
    text: "We have not recorded a route. This is a gap in our data, not proof that recovery is impossible.",
  },
};

export const EXCLUSIONS: Record<Exclusion, string> = {
  other_jurisdiction: "Only for another area",
  not_eligible: "Does not apply to you",
  refused: "Refused by the office",
  unverified: "Not verified, so not used in plans",
  eligibility_unknown: "Needs an answer from you",
};

export const REMOVALS: Record<RemovalReason, string> = {
  already_held: "done: you have it now",
  refused: "refused by the office",
  not_available: "no longer applies to you",
  blocked: "blocked for now",
  replaced: "replaced by another route",
  not_needed: "no longer needed",
  no_plan: "no new plan was found",
};

export const ITEM_STATUS: Record<ItemStatus, string> = {
  held: "You have it",
  recoverable_now: "Can be obtained now",
  recoverable_later: "Can be obtained later",
  blocked: "Blocked",
};

export const CYCLES: Record<CycleStatus, string> = {
  escaped: "Loop with a way out",
  blocked: "Loop that something outside would open",
  deadlock: "Genuine deadlock",
};

export const RULE_STATUS: Record<RuleStatus, string> = {
  draft: "Unverified draft",
  review_ready: "Awaiting human review",
  verified: "Verified",
  stale: "Verification out of date",
  rejected: "Not a route",
};

export const APPLY_BY: Record<ApplyBy, string> = {
  online: "online",
  phone: "by phone",
  post: "by post",
  in_person: "in person",
};

/** What a source is evidence for. */
export const SUPPORTS: Record<Supports, string> = {
  result: "what you get",
  eligibility: "who it is for",
  requires: "what you need",
  fee: "the fee",
  duration: "the time",
  visits: "the visits",
  procedure: "the steps",
};

export const ANSWERS: Record<Answer, string> = {
  met: "Applies to you",
  unmet: "Does not apply to you",
  unknown: "Not answered yet",
};
