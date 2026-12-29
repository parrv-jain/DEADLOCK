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
import type { Catalogue, RuleInfo, RuleList } from "@/lib/api/schema";
import { count } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { RULE_STATUS } from "@/lib/labels";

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
        <Rules listing={rules.data} catalogue={catalogue.data} />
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
  const groups = new Map<string, RuleInfo[]>();
  for (const rule of listing.rules) {
    groups.set(rule.obtains_name, [
      ...(groups.get(rule.obtains_name) ?? []),
      rule,
    ]);
  }
  const { counts, mode } = listing;
  return (
    <>
      {mode === "verified" && counts.verified === 0 && (
        <Notice
          tone="pending"
          title={`None of the ${counts.total} real routes is verified yet`}
        >
          They were drafted from official pages, but nobody has confirmed them.
          Treat each one as a lead, and check it with the office before you act.
        </Notice>
      )}
      <p className="text-muted-foreground">
        {count(counts.total, "route")}: {counts.verified} verified,{" "}
        {counts.draft} unverified drafts
        {counts.stale > 0 && `, ${counts.stale} out of date`}
        {mode === "demo" && ". “Verified” here is part of the fiction."}
      </p>
      {listing.rules.length === 0 && (
        <Notice title="There are no rules to show" />
      )}
      {[...groups].map(([name, rules]) => (
        <Panel key={name}>
          <h2 className="text-xl font-bold">{name}</h2>
          <div className="mt-2 divide-y">
            {rules.map((rule) => (
              <details key={rule.id} className="group py-1">
                <summary className="flex min-h-12 cursor-pointer flex-wrap items-center gap-x-4 gap-y-1 py-2">
                  <ChevronRight
                    className="size-5 shrink-0 text-teal transition-transform group-open:rotate-90"
                    aria-hidden
                  />
                  <span className="min-w-0 flex-1 basis-48 font-semibold group-open:font-bold">
                    {rule.title}
                  </span>
                  <Status
                    tone={rule.status === "verified" ? "good" : "pending"}
                  >
                    {RULE_STATUS[rule.status]}
                  </Status>
                </summary>
                <div className="pb-4">
                  <RuleDetails
                    rule={rule}
                    nameOf={(item) => names.get(item) ?? item}
                  />
                </div>
              </details>
            ))}
          </div>
        </Panel>
      ))}
    </>
  );
}
