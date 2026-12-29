import type { ReactNode } from "react";

import { Sources } from "@/components/rules/sources";
import type {
  EligibilityCondition,
  RequirementGroup,
  RuleInfo,
} from "@/lib/api/schema";
import { count, date, rupees } from "@/lib/format";

type NameOf = (item: string) => string;

/** Everything recorded about one route. Unknown values are said to be unknown, never zero. */
export function RuleDetails({
  rule,
  nameOf,
}: {
  rule: RuleInfo;
  nameOf: NameOf;
}) {
  const estimated = (basis: string) => (basis === "estimate" ? " (estimate)" : "");
  const isFictional = rule.sources.every((source) =>
    new URL(source.url).hostname.endsWith(".invalid"),
  );
  return (
    <dl className="grid gap-x-8 gap-y-4 md:grid-cols-2">
      <Entry title="Office">
        {rule.office}
        <span className="block text-sm text-muted-foreground">
          {rule.jurisdiction === "delhi" ? "Delhi only" : "All of India"}
        </span>
      </Entry>
      <Entry title="Fee, time and visits">
        {rule.fee
          ? `${rupees(rule.fee.paise)}${estimated(rule.fee.basis)}`
          : "Fee unknown"}
        {", "}
        {rule.duration
          ? `${count(rule.duration.days, "day")}${estimated(rule.duration.basis)}`
          : "time unknown"}
        {", "}
        {rule.visits
          ? `${count(rule.visits.count, "visit")}${estimated(rule.visits.basis)}`
          : "visits unknown"}
      </Entry>
      <Entry title="What you need">
        <Requirements groups={rule.requires} nameOf={nameOf} />
        {rule.one_item_per_group && (
          <p className="mt-1 text-sm">
            One document cannot be used for two of these.
          </p>
        )}
      </Entry>
      {rule.eligibility.length > 0 && (
        <Entry title="Who it is for">
          <ul className="list-disc pl-5">
            {rule.eligibility.map((condition) => (
              <li key={condition.fact}>{conditionText(condition, nameOf)}</li>
            ))}
          </ul>
        </Entry>
      )}
      <Lines title="Instructions" lines={rule.instructions} />
      <Lines title="Limitations" lines={rule.limitations} />
      <Lines title="Still unclear" lines={rule.open_questions} />
      <Entry title="Verification">
        {rule.status === "verified" && rule.verified_on
          ? `Checked on ${date(rule.verified_on)}`
          : rule.status === "stale"
            ? "The last check is too old, so the rule is not used in plans."
            : "Nobody has verified this rule. It is not used in plans."}
      </Entry>
      <div className="md:col-span-2">
        <Entry title={isFictional ? "Source" : "Official source"}>
          <Sources
            sources={rule.sources}
            dataset={isFictional ? "synthetic" : "official"}
          />
        </Entry>
      </div>
    </dl>
  );
}

export function Requirements({
  groups,
  nameOf,
}: {
  groups: Pick<RequirementGroup, "purpose" | "items" | "at_least">[];
  nameOf: NameOf;
}) {
  if (!groups.length) return <p>Nothing. You can apply without documents.</p>;
  return (
    <ul className="space-y-2">
      {groups.map((group, index) => (
        <li key={index}>
          <span className="font-semibold">
            {group.purpose ?? `Requirement ${index + 1}`}
            {group.items.length > 1 &&
              ` (any ${group.at_least} of ${group.items.length})`}
          </span>
          <ul className="list-disc pl-5">
            {group.items.map((item) => (
              <li key={item}>{nameOf(item)}</li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}

function conditionText(condition: EligibilityCondition, nameOf: NameOf): string {
  const name = nameOf(condition.fact);
  if (condition.equals !== null) {
    return `${name} ${condition.equals ? "Yes" : "No"}`;
  }
  const limits = [
    condition.minimum !== null && `at least ${condition.minimum}`,
    condition.maximum !== null && `at most ${condition.maximum}`,
  ].filter(Boolean);
  return `${name}: ${limits.join(" and ")}`;
}

function Entry({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm font-bold text-muted-foreground">{title}</dt>
      <dd className="mt-0.5">{children}</dd>
    </div>
  );
}

function Lines({ title, lines }: { title: string; lines: string[] }) {
  if (!lines.length) return null;
  return (
    <Entry title={title}>
      <ul className="list-disc space-y-1 pl-5">
        {lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </Entry>
  );
}
