"use client";

import { ArrowLeft, HistoryIcon } from "lucide-react";
import { useState } from "react";

import { Changes } from "@/components/plan/change-summary";
import { PastWork } from "@/components/plan/history";
import { Timeline } from "@/components/plan/timeline";
import { Loading, Notice, Panel, Problem, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { paths } from "@/lib/api/client";
import type {
  HistoricalPlan,
  HistorySummary,
  PlanResponse,
  SavedHistory as SavedHistoryReply,
} from "@/lib/api/schema";
import { count, date, list, rupees } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { OBJECTIVES, OUTCOMES } from "@/lib/labels";
import { causeText, moment } from "@/lib/saved";
import type { SavedRef } from "@/lib/session";
import {
  amount,
  changeText,
  elapsedText,
  itemNames,
  planTime,
  type NameOf,
} from "@/lib/view";

/** Every saved plan. Looking at an earlier one changes nothing. */
export function SavedHistory({
  saved,
  current,
  past,
}: {
  saved: SavedRef;
  current: PlanResponse;
  past: HistorySummary;
}) {
  const [version, setVersion] = useState<number | null>(null);
  const history = useApi(paths.savedHistory(saved.id), saved.version);
  // An earlier plan never changes, but its comparison with the newest one does.
  const old = useApi(
    version === null ? null : paths.savedPlan(saved.id, version),
    saved.version,
  );
  if (version !== null) {
    return (
      <div className="space-y-4">
        <Button variant="outline" onClick={() => setVersion(null)}>
          <ArrowLeft aria-hidden />
          Back to the history
        </Button>
        {old.problem ? (
          <Problem problem={old.problem} onRetry={old.retry} />
        ) : old.data ? (
          <OldPlan chosen={old.data} current={current} />
        ) : (
          <Loading>Opening plan {version}…</Loading>
        )}
      </div>
    );
  }
  return (
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <Panel aria-labelledby="log">
        <h2 id="log" className="text-xl font-bold">
          How your plan changed
        </h2>
        {history.problem ? (
          <div className="mt-3">
            <Problem problem={history.problem} onRetry={history.retry} />
          </div>
        ) : history.data ? (
          <HistoryList history={history.data} onView={setVersion} />
        ) : (
          <Loading>Loading the history…</Loading>
        )}
      </Panel>
      <PastWork history={past} />
    </div>
  );
}

export function HistoryList({
  history,
  onView,
}: {
  history: SavedHistoryReply;
  onView: (version: number) => void;
}) {
  const nameOf: NameOf = (id) => history.names[id] ?? id;
  return (
    <ol className="mt-3 divide-y" reversed>
      {history.entries.map((entry) => {
        const changes = entry.changes;
        const rows = changes
          ? ([
              ["Time", "days", changes.remaining_days],
              ["Fees", "cost", changes.remaining_cost_paise],
              ["Visits", "visits", changes.remaining_visits],
            ] as const)
          : [];
        return (
          <li key={entry.version} className="py-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="min-w-0 flex-1 basis-48 font-bold">
                Plan {entry.version}: {causeText(entry, nameOf)}
              </p>
              {entry.is_newest ? (
                <Status tone="good">Current plan</Status>
              ) : (
                <Button
                  variant="outline"
                  size="sm"
                  aria-label={`View plan ${entry.version}`}
                  onClick={() => onView(entry.version)}
                >
                  View
                </Button>
              )}
            </div>
            <p className="text-sm text-muted-foreground">
              {moment(entry.created_at)}
            </p>
            <p className="mt-1">{entry.headline}</p>
            {entry.totals && (
              <p className="text-sm">
                {elapsedText(entry.totals.elapsed_days, entry.days_are_minimum)},{" "}
                {rupees(entry.totals.cost_paise)},{" "}
                {count(entry.totals.visits, "visit")},{" "}
                {count(entry.steps, "step")}
              </p>
            )}
            <ul className="mt-1 text-sm text-muted-foreground">
              {rows.map(([title, unit, values]) =>
                values.before !== values.after ? (
                  <li key={title}>
                    {title} left:{" "}
                    {amount(unit, values.before, values.before_is_minimum)}{" "}
                    before, {amount(unit, values.after, values.after_is_minimum)}{" "}
                    after (
                    {changeText(unit, values)})
                  </li>
                ) : null,
              )}
              {changes && changes.goals_unlocked.length > 0 && (
                <li>
                  Within reach again:{" "}
                  {list(changes.goals_unlocked.map(nameOf))}
                </li>
              )}
              {entry.goals_blocked.length > 0 && (
                <li>On hold: {list(entry.goals_blocked.map(nameOf))}</li>
              )}
              {entry.rules_changed && (
                <li className="font-semibold text-ink">
                  Made with a different version of the rules
                </li>
              )}
            </ul>
          </li>
        );
      })}
    </ol>
  );
}

/** One earlier plan, exactly as it was, and clearly not the one to follow. */
export function OldPlan({
  chosen,
  current,
}: {
  chosen: HistoricalPlan;
  current: PlanResponse;
}) {
  const { plan, comparison } = chosen;
  const { result, preferences } = plan.response;
  const names = [itemNames(plan.response), itemNames(current)];
  const nameOf: NameOf = (id) =>
    names.map((find) => find(id)).find((name) => name !== id) ?? id;
  return (
    <div className="space-y-6" data-old-plan={plan.version}>
      <Notice
        tone="pending"
        title={`Earlier plan ${plan.version}, made on ${moment(plan.created_at)}`}
      >
        This is history. Do not follow it. Your current plan is not changed by
        looking at this one.
      </Notice>
      <Panel aria-labelledby="old-plan">
        <h2
          id="old-plan"
          className="flex items-center gap-2 text-2xl font-bold"
        >
          <HistoryIcon className="size-6 shrink-0" aria-hidden />
          {OUTCOMES[result.outcome].title}, at that time
        </h2>
        <p className="mt-2 text-lg">{result.headline}</p>
        <p className="mt-2 text-muted-foreground">
          {result.plan &&
            `${planTime(result.plan)}, ${rupees(result.plan.totals.cost_paise)}, ${count(result.plan.totals.visits, "visit")}. `}
          Preference: {OBJECTIVES[preferences.objective].title}. Rules as of{" "}
          {date(result.as_of)} (version {plan.rules_version}).
        </p>
      </Panel>
      {result.plan && result.plan.steps.length > 0 && (
        <Timeline plan={result.plan} nameOf={nameOf} />
      )}
      {comparison && (
        <Panel aria-labelledby="since-then">
          <h2 id="since-then" className="text-2xl font-bold">
            From this plan to your current one
          </h2>
          <Changes
            changes={comparison.changes}
            previous={comparison.previous}
            headline={current.result.headline}
            deadlocks={current.result.analysis.deadlocks}
            nameOf={nameOf}
          />
        </Panel>
      )}
    </div>
  );
}
