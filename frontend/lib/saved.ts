/** Words for saved cases. A case has no title of its own, so that nobody types a name into one. */
import type {
  CaseStatus,
  HistoryEntry,
  SavedCaseSummary,
  SavedPlanCheck,
} from "@/lib/api/schema";
import { answerText, count, list } from "@/lib/format";
import { OBJECTIVES, type Tone } from "@/lib/labels";
import type { ReplanEvent } from "@/lib/session";
import { elapsedText, type NameOf } from "@/lib/view";

export const CASE_STATUS: Record<CaseStatus, { title: string; tone: Tone }> = {
  recovered: { title: "Everything recovered", tone: "good" },
  under_way: { title: "Under way", tone: "good" },
  partly_on_hold: { title: "Part of it is on hold", tone: "pending" },
  on_hold: { title: "On hold", tone: "blocked" },
  needs_plan: { title: "Needs a new plan", tone: "pending" },
};

export const caseTitle = (summary: SavedCaseSummary) =>
  titleFor(
    summary.scenario_title,
    summary.goals.map((goal) => goal.name),
  );

export function titleFor(scenario: string | null, names: string[]): string {
  if (scenario) return scenario;
  const more = names.length - 2;
  return `Recovery of ${more > 1 ? list([...names.slice(0, 2), `${more} more`]) : list(names)}`;
}

export function progressText(summary: SavedCaseSummary): string {
  const {
    goals,
    applications_done,
    applications_in_progress,
    steps_left,
    days_left,
    days_are_minimum,
  } = summary;
  const recovered = goals.filter((goal) => goal.state === "recovered").length;
  const parts = [`${recovered} of ${goals.length} recovered`];
  if (steps_left) parts.push(`${count(steps_left, "step")} left`);
  if (applications_in_progress) {
    parts.push(`${count(applications_in_progress, "application")} in progress`);
  }
  if (steps_left && days_left !== null) {
    parts.push(
      days_are_minimum && !days_left
        ? "time left not known"
        : elapsedText(days_left, days_are_minimum).toLowerCase(),
    );
  }
  if (applications_done) {
    parts.push(`${count(applications_done, "application")} behind you`);
  }
  return parts.join(", ");
}

/** In the time zone of the reader. */
export function moment(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", {
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function day(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function eventText(event: ReplanEvent, nameOf: NameOf): string {
  switch (event.type) {
    case "application_started":
      return `Applied: ${nameOf(event.route)}`;
    case "progress_updated":
      return `Progress: ${nameOf(event.route)}`;
    case "application_stopped":
      return event.by_mistake
        ? `Not applied after all: ${nameOf(event.route)}`
        : `Stopped: ${nameOf(event.route)}`;
    case "route_refused":
      return `Refused: ${nameOf(event.route)}`;
    case "item_recovered":
      return `Recovered: ${nameOf(event.item)}`;
    case "item_found":
      return `Now available: ${nameOf(event.item)}`;
    case "fact_corrected":
      return `Corrected: ${nameOf(event.fact)} ${event.value === null || event.value === undefined ? "Not sure" : answerText(event.value)}`;
    case "goals_changed":
      return `Changed what you need: ${list(event.goals.map(nameOf))}`;
    case "preferences_changed":
      return `New preference: ${OBJECTIVES[event.preferences.objective ?? "fastest"].title}`;
  }
}

export function causeText(entry: HistoryEntry, nameOf: NameOf): string {
  if (entry.event) return eventText(entry.event, nameOf);
  return {
    first: "First saved plan",
    event: "Something happened",
    case_edited: "You changed your answers",
    planned_again: entry.rules_changed
      ? "Planned again with newer rules"
      : "Planned again",
  }[entry.cause];
}

/** Why a saved plan may not be followed any more. */
export function outdatedReasons(check: SavedPlanCheck): string[] {
  return [
    check.case_changed && "Your answers have changed since this plan was made.",
    check.rules_changed && "The rules have changed since this plan was made.",
    check.verifications_changed &&
      "Which rules count as verified has changed since this plan was made.",
  ].filter((reason) => reason !== false);
}
