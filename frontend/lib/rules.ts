/** Words and filters for the rules page. Unknown values stay unknown, never zero. */
import type { PlanStep, RuleInfo, RuleStatus } from "@/lib/api/schema";
import { count, rupees } from "@/lib/format";

const estimated = (basis: string) => (basis === "estimate" ? " (estimate)" : "");

export function feeText(fee: RuleInfo["fee"]): string {
  if (!fee) return "Fee unknown";
  if (fee.paise === 0) return `No fee${estimated(fee.basis)}`;
  const amount =
    fee.lowest_paise === null
      ? rupees(fee.paise)
      : `${rupees(fee.lowest_paise)} to ${rupees(fee.paise)}`;
  return amount + estimated(fee.basis);
}

export function durationText(duration: RuleInfo["duration"]): string {
  if (!duration) return "Time unknown";
  if (duration.immediate) return "Immediate, on the same day";
  const post = { included: ", with the post", extra: ", plus the post" };
  return (
    count(duration.days, "day") +
    (duration.post ? post[duration.post] : "") +
    estimated(duration.basis)
  );
}

export function visitsText(visits: RuleInfo["visits"]): string {
  if (!visits) return "Visits unknown";
  return (
    (visits.count ? count(visits.count, "visit") : "No visit") +
    estimated(visits.basis)
  );
}

/** The same for one step of a plan, in running text: "about 3 days", "no fee". */
export function stepMetrics(step: PlanStep): string[] {
  if (step.progress) return leftMetrics(step);
  const about = (basis: string) => (basis === "estimate" ? "about " : "");
  const none = (what: string, basis: string) => `no ${what}${estimated(basis)}`;
  const fee =
    step.fee_lowest_paise === null
      ? rupees(step.fee_paise)
      : `${rupees(step.fee_lowest_paise)} to ${rupees(step.fee_paise)}`;
  return [
    step.is_immediate
      ? "result at once"
      : about(step.duration_basis) + count(step.duration_days, "day"),
    step.fee_paise ? about(step.fee_basis) + fee : none("fee", step.fee_basis),
    step.visits
      ? about(step.visits_basis) + count(step.visits, "visit")
      : none("visit", step.visits_basis),
  ];
}

/** What is left of an application in progress. */
function leftMetrics({ progress, fee_paise, visits }: PlanStep): string[] {
  const days = progress!.days_left;
  return [
    days === null ? "time left unknown" : `about ${count(days, "day")} left`,
    fee_paise
      ? `${rupees(fee_paise)} still to pay`
      : progress!.fee_paid
        ? "fee paid"
        : "no fee",
    visits ? `${count(visits, "visit")} left` : "no visit left",
  ];
}

/** An empty value means all. */
export type RuleFilter = {
  document: string;
  jurisdiction: RuleInfo["jurisdiction"] | "";
  status: RuleStatus | "";
};

export const NO_FILTER: RuleFilter = {
  document: "",
  jurisdiction: "",
  status: "",
};

export function filterRules(rules: RuleInfo[], filter: RuleFilter): RuleInfo[] {
  return rules.filter(
    (rule) =>
      (!filter.document || rule.obtains === filter.document) &&
      (!filter.jurisdiction || rule.jurisdiction === filter.jurisdiction) &&
      (!filter.status || rule.status === filter.status),
  );
}
