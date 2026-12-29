/** Lookups shared by the parts of the dashboard. They reshape a reply and compute no plans. */
import type {
  Difference,
  Objective,
  Plan,
  PlanResponse,
  PlanStep,
  SuggestedEvent,
} from "@/lib/api/schema";
import { count, list, rupees } from "@/lib/format";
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

/** Whether an event would still change this case. A repeated refusal would be rejected. */
export function isUseful(event: ReplanEvent, response: PlanResponse): boolean {
  const { case: current, preferences, result } = response;
  switch (event.type) {
    case "route_refused":
      return (
        !current.refused_routes.includes(event.route) &&
        !current.history.some((past) => past.route === event.route)
      );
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

export function amount(unit: keyof typeof UNITS, value: number | null): string {
  return value === null ? "No plan" : UNITS[unit](value);
}

export function changeText(
  unit: keyof typeof UNITS,
  { change }: Difference,
): string {
  if (change === null) return "";
  if (change === 0) return "Same";
  return `${UNITS[unit](Math.abs(change))} ${change > 0 ? "more" : "less"}`;
}

/** How long a whole plan takes. Nought days is a known answer, so it is said in words. */
export function elapsedText(days: number): string {
  return days === 0 ? "Same day" : count(days, "day");
}

/** When a step begins. "Right away" only if nothing else comes first. */
export function startText(step: PlanStep): string {
  if (step.start_day > 0) return `Day ${step.start_day}`;
  return step.order_in_day > 1 ? "Same day" : "Right away";
}

/** When its result is there. */
export function endText(step: PlanStep): string {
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
