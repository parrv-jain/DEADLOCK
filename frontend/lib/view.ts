/** Lookups shared by the parts of the dashboard. They reshape a reply and compute no plans. */
import type {
  ActionStatus,
  ChecklistEntry,
  Difference,
  Objective,
  Plan,
  PlanResponse,
  PlanStep,
  ProgressSummary,
  SuggestedEvent,
} from "@/lib/api/schema";
import { count, date, list, rupees } from "@/lib/format";
import { COVERAGE_GAP, isGap, OUTCOMES, type Tone } from "@/lib/labels";
import type { ReplanEvent } from "@/lib/session";

export type NameOf = (item: string) => string;

export function itemNames(response: PlanResponse): NameOf {
  const names = new Map(
    response.result.analysis.items.map((item) => [item.id, item.name]),
  );
  return (item) => names.get(item) ?? item;
}

export function goalCounts(response: PlanResponse) {
  const { goals, goals_already_held, goals_blocked } = response.result;
  const planned = response.result.plan?.goals.length ?? 0;
  return {
    total: goals.length,
    held: goals_already_held.length,
    planned,
    blocked: goals_blocked.length,
  };
}

/** True if nothing is planned only because our own data is not complete or not confirmed. */
export function isCoverageGap({ result, board }: PlanResponse): boolean {
  const reasons = board.on_hold.map((hold) => hold.reason);
  return (
    result.outcome === "blocked" &&
    reasons.some(isGap) &&
    reasons.every(
      (reason) =>
        isGap(reason) ||
        reason === "eligibility_unknown" ||
        reason === "not_eligible",
    )
  );
}

export function outcomeOf(response: PlanResponse): { title: string; tone: Tone } {
  return isCoverageGap(response)
    ? COVERAGE_GAP
    : OUTCOMES[response.result.outcome];
}

/** What to look at first. It points to something in the reply and never adds a step. */
export type NextUp =
  | { kind: "step"; step: PlanStep; others: number }
  | { kind: "wait"; progress: ProgressSummary }
  | { kind: "question"; facts: string[] }
  | { kind: "unlock"; items: string[]; goal: string }
  | { kind: "gap"; leads: number }
  | { kind: "done" };

export function nextUp(response: PlanResponse): NextUp | null {
  const { result, board, progress } = response;
  const steps = (result.plan?.steps ?? []).filter((step) =>
    board.do_now.includes(step.route),
  );
  if (steps.length) {
    return { kind: "step", step: steps[0], others: steps.length - 1 };
  }
  // The application that is expected first. One without a date comes last.
  const [running] = [...progress].sort(
    (a, b) => (a.days_left ?? Infinity) - (b.days_left ?? Infinity),
  );
  if (running) return { kind: "wait", progress: running };
  if (result.outcome === "nothing_to_do") return { kind: "done" };
  const open = board.on_hold.some((hold) => hold.reason === "eligibility_unknown");
  if (open) return { kind: "question", facts: result.analysis.unanswered_facts };
  const [way] = board.on_hold
    .flatMap((hold) =>
      (hold.unlock_options?.sets ?? []).map((items) => ({
        items,
        goal: hold.item,
      })),
    )
    .sort((a, b) => a.items.length - b.items.length);
  if (way) return { kind: "unlock", ...way };
  if (board.on_hold.some((hold) => isGap(hold.reason))) {
    const leads = new Set(board.on_hold.flatMap((hold) => hold.unverified_leads));
    return { kind: "gap", leads: leads.size };
  }
  return null;
}

/** Whether an event would still change this case. A repeated refusal would be rejected. */
export function isUseful(event: ReplanEvent, response: PlanResponse): boolean {
  const { case: current, preferences, result } = response;
  switch (event.type) {
    case "route_refused":
      return (
        !current.refused_routes.includes(event.route) &&
        !current.history.some(
          (past) => past.route === event.route && past.result !== "stopped",
        )
      );
    case "application_started":
      return (
        !current.refused_routes.includes(event.route) &&
        !current.in_progress.some((entry) => entry.route === event.route)
      );
    case "progress_updated":
    case "application_stopped":
      return current.in_progress.some((entry) => entry.route === event.route);
    case "item_recovered":
    case "item_found":
      return !result.held.includes(event.item);
    case "fact_corrected":
      return (current.facts[event.fact] ?? null) !== event.value;
    case "goals_changed":
      return (
        [...event.goals].sort().join() !== [...current.goals].sort().join()
      );
    case "preferences_changed":
      return event.preferences.objective !== preferences.objective;
  }
}

export function usefulEvents(
  events: SuggestedEvent[],
  response: PlanResponse,
): SuggestedEvent[] {
  return events.filter(({ event }) => isUseful(event, response));
}

/** Which preferences a plan is the answer to. One plan can win on several. */
export function winsOn(plan: Plan): Objective[] {
  return plan.best_for.length ? plan.best_for : [plan.objective];
}

const UNITS = {
  days: (value: number) => count(value, "day"),
  cost: rupees,
  visits: (value: number) => count(value, "visit"),
};

export function amount(
  unit: keyof typeof UNITS,
  value: number | null,
  isMinimum = false,
): string {
  if (value === null) return "No plan";
  if (isMinimum && value === 0) return "Not known";
  return `${isMinimum ? "at least " : ""}${UNITS[unit](value)}`;
}

export function changeText(
  unit: keyof typeof UNITS,
  { change, before_is_minimum, after_is_minimum }: Difference,
): string {
  if (change === null) return "";
  if (before_is_minimum || after_is_minimum) return "Not known";
  if (change === 0) return "Same";
  return `${UNITS[unit](Math.abs(change))} ${change > 0 ? "more" : "less"}`;
}

/** How long a whole plan takes. Nought days is a known answer, so it is said in words. */
export function elapsedText(days: number, isMinimum = false): string {
  if (isMinimum) return days === 0 ? "Not known" : `At least ${count(days, "day")}`;
  return days === 0 ? "Same day" : count(days, "day");
}

/** The same for a plan. One application without a known end makes the total a minimum. */
export function planTime(plan: Plan): string {
  return elapsedText(plan.totals.elapsed_days, plan.open_ended.length > 0);
}

/** When a step begins. "Right away" only if nothing else comes first. */
export function startText(step: PlanStep): string {
  if (step.progress) return "In progress";
  if (step.dates_open) {
    return step.start_day > 0 ? `Not before day ${step.start_day}` : "Date open";
  }
  if (step.start_day > 0) return `Day ${step.start_day}`;
  return step.order_in_day > 1 ? "Same day" : "Right away";
}

/** When its result is there. */
export function endText(step: PlanStep): string {
  if (step.progress?.days_left === null) return "end not known";
  if (step.dates_open) {
    return step.is_immediate
      ? "result at once"
      : `takes ${count(step.duration_days, "day")}`;
  }
  if (step.progress) {
    return step.finish_day ? `until about day ${step.finish_day}` : "due today";
  }
  return step.is_immediate ? "result at once" : `to day ${step.finish_day}`;
}

/** "step 1" or "steps 1 and 2", for the routes a step waits for. */
export function stepNumbers(routes: string[], plan: Plan): string {
  const numbers = plan.steps
    .filter((step) => routes.includes(step.route))
    .map((step) => String(step.number));
  return `${numbers.length === 1 ? "step" : "steps"} ${list(numbers)}`;
}

/** The other steps that can be done at the same time, as the backend grouped them. */
export function alongside(step: PlanStep, plan: Plan): string[] {
  const stage = plan.stages.find(({ routes }) => routes.includes(step.route));
  return stage?.routes.filter((route) => route !== step.route) ?? [];
}

/** What a person was told, or the usual time, and never a promise. */
export function expectedText(progress: ProgressSummary): string {
  const { expected_on, days_left, is_overdue, time_left } = progress;
  if (expected_on === null || days_left === null) {
    return is_overdue && expected_on !== null
      ? `Was expected by ${date(expected_on)}. Nobody knows how much longer it takes.`
      : "Nobody knows how much longer it takes.";
  }
  const basis =
    time_left === "reported"
      ? "as you reported"
      : progress.usual_days_basis === "official"
        ? "by the official time"
        : "by an estimate";
  const when = days_left === 0 ? "today" : `in ${count(days_left, "day")}`;
  return `Expected ${when}, on ${date(expected_on)}, ${basis}. Not a promise.`;
}

/** Fees and visits of an application in progress: what is behind the person, and what is left. */
export function progressFacts(progress: ProgressSummary): string[] {
  const { fee_paid, paid_paise, fee_left_paise, visits_done, visits_left } =
    progress;
  const fee = fee_paid
    ? `Fee paid${paid_paise === null ? "" : `: ${rupees(paid_paise)}`}`
    : fee_left_paise === 0
      ? "No fee"
      : `Fee still to pay${fee_left_paise === null ? "" : `: ${rupees(fee_left_paise)}`}`;
  const left =
    visits_left === null ? "" : `, ${visits_left ? visits_left : "none"} left`;
  return [fee, `${count(visits_done, "visit")} made${left}`];
}

/** The sections of the checklist, in the order in which they matter. */
export const SECTIONS: { title: string; of: ActionStatus[] }[] = [
  { title: "Ready to do now", of: ["ready"] },
  { title: "In progress", of: ["in_progress"] },
  { title: "Upcoming", of: ["upcoming"] },
  { title: "Completed", of: ["completed"] },
  { title: "Refused or stopped", of: ["refused", "stopped"] },
];

export function entriesOf(
  entries: ChecklistEntry[],
  of: ActionStatus[],
): ChecklistEntry[] {
  return entries.filter((entry) => of.includes(entry.status));
}
