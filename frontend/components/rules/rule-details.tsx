import type { ReactNode } from "react";

import { Sources } from "@/components/rules/sources";
import type {
  EligibilityCondition,
  RequirementGroup,
  RuleInfo,
} from "@/lib/api/schema";
import { date, list } from "@/lib/format";
import { APPLY_BY, PAGE_LINKS } from "@/lib/labels";
import { durationText, feeText, visitsText } from "@/lib/rules";

type NameOf = (item: string) => string;

/** Everything recorded about one route. Unknown values are said to be unknown, never zero. */
export function RuleDetails({
  rule,
  nameOf,
}: {
  rule: RuleInfo;
  nameOf: NameOf;
}) {
  const metrics = [
    { text: feeText(rule.fee), note: rule.fee?.note },
    { text: durationText(rule.duration), note: rule.duration?.note },
    { text: visitsText(rule.visits), note: rule.visits?.note },
  ];
  const isFictional = rule.sources.every((source) =>
    new URL(source.url).hostname.endsWith(".invalid"),
  );
  return (
    <dl className="grid gap-x-8 gap-y-4 md:grid-cols-2">
      {rule.status_reason && (
        <div className="md:col-span-2">
          <Entry title="Why this does not work">{rule.status_reason}</Entry>
        </div>
      )}
      <Entry title="Office">
        {rule.office}
        <span className="block text-sm text-muted-foreground">
          {rule.jurisdiction === "delhi" ? "Delhi only" : "All of India"}
        </span>
        {rule.apply_by.length > 0 && (
          <span className="block">
            Apply {list(rule.apply_by.map((way) => APPLY_BY[way]), "or")}
          </span>
        )}
        {rule.application_url && !isFictional && (
          <a
            href={rule.application_url}
            target="_blank"
            rel="noreferrer noopener"
            className="font-semibold break-words text-teal underline"
          >
            {rule.application_page
              ? PAGE_LINKS[rule.application_page]
              : "Open the official page"}
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        )}
      </Entry>
      <Entry title="Fee, time and visits">
        <ul className="space-y-1">
          {metrics.map(({ text, note }) => (
            <li key={text}>
              {text}
              {note && (
                <span className="block text-sm text-muted-foreground">
                  {note}
                </span>
              )}
            </li>
          ))}
        </ul>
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
      <Lines title="Where official sources disagree" lines={rule.conflicts} />
      <Lines title="Points the reviewer should confirm" lines={rule.review_notes} />
      <Lines title="Still unclear" lines={rule.open_questions} />
      <Entry title="Verification">
        {rule.status === "verified" && rule.verified_on
          ? `Checked on ${date(rule.verified_on)}`
          : rule.status === "stale"
            ? "The last check is too old, so the rule is not used in plans."
            : rule.status === "review_ready"
              ? "Researched and complete, but no person has confirmed it. It is not used in plans."
              : rule.status === "rejected"
                ? "Never used in plans and never offered as a lead."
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
