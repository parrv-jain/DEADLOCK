/** Plain words for the API's values. The Record types make a missing value a compile error. */
import type {
  ActionStatus,
  Answer,
  ApplicationPage,
  ApplicationResult,
  ApplyBy,
  BlockReason,
  CycleStatus,
  Exclusion,
  GuidanceKind,
  ItemStatus,
  LinkKind,
  Objective,
  OptionState,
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

/** A gap in our own data. Nothing is known to be in the person's way. */
export const isGap = (reason: BlockReason) =>
  reason === "no_verified_route" || reason === "no_known_route";

/** Instead of "blocked" while the only problem is that nobody has confirmed the rules yet. */
export const COVERAGE_GAP: { title: string; text: string; tone: Tone } = {
  title: "We lack verified information",
  text: "No person has confirmed a rule for these documents yet, so DEADLOCK does not plan with them. This is a gap in our information. It does not mean that recovery is impossible.",
  tone: "pending",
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
  unsupported_application: "Applied for, but something it needs is missing",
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
  in_progress: "Applied for, not here yet",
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

/** Where an application stands. Only `ready` and `upcoming` are worked out from the plan. */
export const ACTIONS: Record<
  ActionStatus,
  { title: string; text: string; tone: Tone }
> = {
  ready: {
    title: "Ready to do now",
    text: "Not started. You have everything it needs.",
    tone: "good",
  },
  in_progress: {
    title: "In progress",
    text: "You have applied. The document is not here yet.",
    tone: "pending",
  },
  upcoming: {
    title: "Upcoming",
    text: "Cannot start yet. It waits for an earlier step.",
    tone: "neutral",
  },
  completed: { title: "Completed", text: "You have the document.", tone: "good" },
  refused: {
    title: "Refused",
    text: "The office said no. The plan does not use this way again.",
    tone: "blocked",
  },
  stopped: {
    title: "Stopped",
    text: "You gave this application up. The way is still open.",
    tone: "neutral",
  },
};

export const PAST_RESULTS: Record<ApplicationResult, string> = {
  recovered: "recovered",
  refused: "refused",
  stopped: "stopped by you",
};

export const OPTION_STATES: Record<OptionState, { title: string; tone: Tone }> = {
  available: { title: "You have it", tone: "good" },
  in_progress: { title: "Applied for, not here yet", tone: "pending" },
  planned: { title: "From an earlier step", tone: "pending" },
  obtainable: { title: "Could be obtained", tone: "neutral" },
  unanswered: { title: "Needs an answer from you", tone: "pending" },
  missing: { title: "Missing", tone: "blocked" },
};

/** Says what a page is for, so that nobody takes an explanation for a form. */
export const LINKS: Record<LinkKind, { title: string; text: string }> = {
  form: {
    title: "Application page",
    text: "You can apply there. Opening it hands nothing in.",
  },
  portal: {
    title: "Official website",
    text: "Its start page. Look for the service from there.",
  },
  information: {
    title: "Official information",
    text: "Explains the procedure. You cannot apply on this page.",
  },
  evidence: {
    title: "Source of the rule",
    text: "What the requirements above rest on.",
  },
};

export const PAGE_LINKS: Record<ApplicationPage, string> = {
  form: "Open the application page",
  portal: "Open the official website",
  information: "Read the official information",
};

export const GUIDANCE: Record<GuidanceKind, { title: string; tone: Tone }> = {
  deadlock: { title: "Genuine deadlock", tone: "deadlock" },
  missing_prerequisite: { title: "Something is missing", tone: "blocked" },
  eligibility_unknown: { title: "A question is open", tone: "pending" },
  unverified_rules: { title: "No verified rule yet", tone: "pending" },
  no_known_route: { title: "No rule in our data", tone: "pending" },
  refused: { title: "Every route was refused", tone: "blocked" },
  not_eligible: { title: "No route applies to you", tone: "blocked" },
  planner_limit: { title: "The planner did not finish", tone: "pending" },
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
