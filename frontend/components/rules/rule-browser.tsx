"use client";

import { ChevronRight } from "lucide-react";
import { useId, useState } from "react";

import { ModeBanner } from "@/components/mode-banner";
import { RuleDetails } from "@/components/rules/rule-details";
import {
  Loading,
  Notice,
  Panel,
  Problem,
  Status,
} from "@/components/ui/basics";
import { paths } from "@/lib/api/client";
import type {
  Catalogue,
  RuleInfo,
  RuleList,
  RuleStatus,
} from "@/lib/api/schema";
import { count } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { RULE_STATUS, type Tone } from "@/lib/labels";
import { filterRules, NO_FILTER, type RuleFilter } from "@/lib/rules";

const TONES: Record<RuleStatus, Tone> = {
  draft: "pending",
  review_ready: "neutral",
  verified: "good",
  stale: "pending",
  rejected: "blocked",
};

export function RuleBrowser() {
  const [scenarioId, setScenarioId] = useState<string | null>(null);
  const scenarios = useApi(paths.scenarios());
  const rules = useApi(paths.rules(scenarioId));
  const catalogue = useApi(paths.documents(scenarioId));
  const id = useId();
  const chosen = scenarios.data?.scenarios.find((s) => s.id === scenarioId);
  const problem = rules.problem ?? catalogue.problem;
  return (
    <div className="mt-8 space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor={id} className="font-bold">
          Show
        </label>
        <select
          id={id}
          value={scenarioId ?? ""}
          onChange={(event) => setScenarioId(event.target.value || null)}
          className="h-11 max-w-full rounded-lg border border-input bg-card px-3"
        >
          <option value="">Real rules (Delhi and national)</option>
          <optgroup label="Fictional rules of a demonstration">
            {scenarios.data?.scenarios.map((scenario) => (
              <option key={scenario.id} value={scenario.id}>
                {scenario.title}
              </option>
            ))}
          </optgroup>
        </select>
      </div>
      <ModeBanner
        mode={scenarioId ? "demo" : "verified"}
        scenario={chosen ?? null}
      />
      {problem ? (
        <Problem
          problem={problem}
          onRetry={() => {
            rules.retry();
            catalogue.retry();
          }}
        />
      ) : rules.data && catalogue.data ? (
        <Rules
          key={scenarioId}
          listing={rules.data}
          catalogue={catalogue.data}
        />
      ) : (
        <Loading>Loading rules…</Loading>
      )}
    </div>
  );
}

export function Rules({
  listing,
  catalogue,
}: {
  listing: RuleList;
  catalogue: Catalogue;
}) {
  const names = new Map(
    [
      ...catalogue.documents,
      ...catalogue.evidence,
      ...catalogue.questions,
      ...catalogue.benefits,
    ].map((item) => [item.id, item.name]),
  );
  const nameOf = (item: string) => names.get(item) ?? item;
  const [filter, setFilter] = useState<RuleFilter>(NO_FILTER);
  const { counts, mode } = listing;
  const all = [...listing.rules, ...listing.rejected];
  const shown = filterRules(listing.rules, filter);
  const rejected = filterRules(listing.rejected, filter);
  const groups = new Map<string, RuleInfo[]>();
  for (const rule of shown) {
    groups.set(rule.obtains_name, [
      ...(groups.get(rule.obtains_name) ?? []),
      rule,
    ]);
  }
  return (
    <>
      {mode === "verified" && counts.verified === 0 && (
        <Notice
          tone="pending"
          title={`None of the ${counts.total} real routes is verified yet`}
        >
          They were researched on official pages, but nobody has confirmed them.
          Treat each one as a lead, and check it with the office before you act.
        </Notice>
      )}
      {mode === "verified" && (
        <p className="max-w-3xl text-muted-foreground">
          {listing.notice} DEADLOCK is not a government service. Rules, fees and
          times change, and the office always decides. Confirm them on the
          official page linked with each route.
        </p>
      )}
      <p className="text-muted-foreground">
        {count(counts.total, "route")}: {counts.verified} verified,{" "}
        {counts.review_ready > 0 &&
          `${counts.review_ready} awaiting human review, `}
        {count(counts.draft, "unverified draft")}
        {counts.stale > 0 && `, ${counts.stale} out of date`}
        {mode === "demo" && ". “Verified” here is part of the fiction."}
      </p>
      {all.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-3">
          <Filter
            label="Document"
            value={filter.document}
            options={[
              ...new Map(all.map((rule) => [rule.obtains, rule.obtains_name])),
            ]}
            onChange={(document) => setFilter({ ...filter, document })}
          />
          <Filter
            label="Area"
            value={filter.jurisdiction}
            options={[
              ["national", "All of India"],
              ["delhi", "Delhi only"],
            ]}
            onChange={(jurisdiction) => setFilter({ ...filter, jurisdiction })}
          />
          <Filter
            label="Status"
            value={filter.status}
            options={(Object.keys(RULE_STATUS) as RuleStatus[])
              .filter((status) => all.some((rule) => rule.status === status))
              .map((status) => [status, RULE_STATUS[status]])}
            onChange={(status) => setFilter({ ...filter, status })}
          />
        </div>
      )}
      <p role="status" className="sr-only">
        {count(shown.length + rejected.length, "route")} shown
      </p>
      {shown.length + rejected.length === 0 && (
        <Notice
          title={
            all.length ? "No route matches" : "There are no rules to show"
          }
        >
          {all.length > 0 && "Choose “All” in one of the lists above."}
        </Notice>
      )}
      {[...groups].map(([name, rules]) => (
        <Panel key={name}>
          <h2 className="text-xl font-bold">{name}</h2>
          <div className="mt-2 divide-y">
            {rules.map((rule) => (
              <RuleEntry key={rule.id} rule={rule} nameOf={nameOf} />
            ))}
          </div>
        </Panel>
      ))}
      {rejected.length > 0 && (
        <Panel>
          <h2 className="text-xl font-bold">Looks like a way, but is not</h2>
          <p className="mt-1 text-muted-foreground">
            Official pages rule these out. They are never used or offered.
          </p>
          <div className="mt-2 divide-y">
            {rejected.map((rule) => (
              <RuleEntry key={rule.id} rule={rule} nameOf={nameOf} />
            ))}
          </div>
        </Panel>
      )}
    </>
  );
}

function RuleEntry({
  rule,
  nameOf,
}: {
  rule: RuleInfo;
  nameOf: (item: string) => string;
}) {
  return (
    <details className="group py-1">
      <summary className="flex min-h-12 cursor-pointer flex-wrap items-center gap-x-4 gap-y-1 py-2">
        <ChevronRight
          className="size-5 shrink-0 text-teal transition-transform group-open:rotate-90"
          aria-hidden
        />
        <span className="min-w-0 flex-1 basis-48 font-semibold group-open:font-bold">
          {rule.title}
        </span>
        <Status tone={TONES[rule.status]}>{RULE_STATUS[rule.status]}</Status>
      </summary>
      <div className="pb-4">
        <RuleDetails rule={rule} nameOf={nameOf} />
      </div>
    </details>
  );
}

function Filter<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T | "";
  options: [T, string][];
  onChange: (value: T | "") => void;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="text-sm font-bold">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value as T | "")}
        className="mt-1 h-11 w-full rounded-lg border border-input bg-card px-3"
      >
        <option value="">All</option>
        {options.map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}
