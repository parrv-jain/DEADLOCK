/** How the demonstrations are arranged. The scenarios themselves come from the backend. */
import type { ScenarioSummary } from "@/lib/api/schema";

/** The one that shows everything in a single story. */
export const FEATURED = "flood";

type DemoGroup = { title: string; text: string; ids: string[] };

const GROUPS: DemoGroup[] = [
  {
    title: "Deadlock and unlock",
    text: "When do documents really lock each other out, and what opens them again?",
    ids: ["deadlock", "cycle_with_exit", "two_deadlocks"],
  },
  {
    title: "Optimisation",
    text: "The same goal, planned for time, money or visits.",
    ids: ["plan_choices", "shared_prerequisite", "same_day"],
  },
  {
    title: "Dynamic replanning",
    text: "What happens when an office refuses, or an answer or a rule is missing.",
    ids: ["refusal_with_alternative", "eligibility", "draft_only"],
  },
];

/** What to look out for. A scenario without an entry is shown without one. */
export const SHOWS: Record<string, string> = {
  flood: "Dependencies, alternatives, refusals, a genuine deadlock and the way out",
  deadlock: "Genuine deadlock and the smallest way to unlock it",
  cycle_with_exit: "A loop that is not a deadlock, because one way leads out",
  two_deadlocks: "Two deadlocks at once, and a plan for what is left",
  plan_choices: "Fastest, cheapest and fewest visits compared",
  shared_prerequisite: "Applications that run at the same time",
  same_day: "Several results on one day, in the right order",
  refusal_with_alternative: "A new plan after a refusal, with before and after",
  eligibility: "An open question is never taken for a yes",
  draft_only: "A gap in the rules is not called a deadlock",
};

/** Every scenario appears exactly once, also one that has no group yet. */
export function groupDemos(
  scenarios: ScenarioSummary[],
): { title: string; text: string; scenarios: ScenarioSummary[] }[] {
  const rest = scenarios.filter(({ id }) => id !== FEATURED);
  const known = new Set(GROUPS.flatMap((group) => group.ids));
  return [
    ...GROUPS.map(({ title, text, ids }) => ({
      title,
      text,
      scenarios: ids.flatMap((id) => rest.filter((entry) => entry.id === id)),
    })),
    {
      title: "More examples",
      text: "Other situations to try.",
      scenarios: rest.filter(({ id }) => !known.has(id)),
    },
  ].filter((group) => group.scenarios.length > 0);
}
