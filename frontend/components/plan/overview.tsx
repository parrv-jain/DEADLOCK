import type { ReactNode } from "react";

import { Notice, Panel, Status } from "@/components/ui/basics";
import type { PlanResponse } from "@/lib/api/schema";
import { count, rupees } from "@/lib/format";
import { OBJECTIVES, OUTCOMES, SOLVER } from "@/lib/labels";
import { goalCounts, planTime } from "@/lib/view";

export function Overview({ response }: { response: PlanResponse }) {
  const { result, preferences, history, progress } = response;
  const { plan } = result;
  const outcome = OUTCOMES[result.outcome];
  const goals = goalCounts(response);
  const estimated = (total: string) =>
    plan?.estimated.includes(total) ? "estimate" : "official values";
  return (
    <Panel aria-labelledby="overview">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 id="overview" className="text-2xl font-bold">
          {outcome.title}
        </h2>
        <Status tone={outcome.tone}>
          {goals.held + goals.planned} of {goals.total} within reach
        </Status>
      </div>
      <p className="mt-2 max-w-3xl text-lg">{result.headline}</p>

      <div className="mt-5 border-t pt-4 xl:grid xl:grid-cols-[31rem_1fr] xl:gap-10">
      {plan && (
        <dl className="mb-4 grid grid-cols-3 gap-3">
          <Figure
            title="Time left"
            value={planTime(plan)}
            note={
              plan.open_ended.length
                ? "an application has no known end"
                : estimated("elapsed_days")
            }
          />
          <Figure
            title="Fees left"
            value={rupees(plan.totals.cost_paise)}
            note={estimated("cost_paise")}
          />
          <Figure
            title="Visits left"
            value={String(plan.totals.visits)}
            note={estimated("visits")}
          />
        </dl>
      )}

      <dl className="grid content-start gap-x-8 gap-y-3 sm:grid-cols-2">
        <Fact title="Goals">
          {goals.held} recovered, {goals.planned} in the plan, {goals.blocked}{" "}
          on hold
        </Fact>
        <Fact title="Your preference">
          {OBJECTIVES[preferences.objective].title}
        </Fact>
        {plan && (
          <Fact title="Result of the search">
            {SOLVER[plan.solver.status].title}
            <span className="block text-sm text-muted-foreground">
              {SOLVER[plan.solver.status].text}
            </span>
          </Fact>
        )}
        {progress.length > 0 && (
          <Fact title="In progress">
            {count(progress.length, "application")}
            <span className="block text-sm text-muted-foreground">
              Only what is left of them is in the figures above.
            </span>
          </Fact>
        )}
        {history.applications.length > 0 && (
          <Fact title="Already behind you">
            {history.has_unknown_values &&
            !history.paid_paise &&
            !history.visits
              ? count(history.applications.length, "application")
              : `${history.has_unknown_values ? "At least " : ""}${rupees(history.paid_paise)}, ${count(history.visits, "visit")}`}
            <span className="block text-sm text-muted-foreground">
              Not part of the figures above.
            </span>
          </Fact>
        )}
      </dl>
      </div>

      {result.notices.length + result.problems.length > 0 && (
        <div className="mt-4 space-y-2">
          {result.problems.length > 0 && (
            <Notice tone="blocked" title="The planner reported a problem">
              {result.problems.map((problem) => (
                <p key={problem}>{problem}</p>
              ))}
            </Notice>
          )}
          {result.notices.map((notice) => (
            <p key={notice} className="text-sm text-muted-foreground">
              {notice}
            </p>
          ))}
        </div>
      )}
      <details className="mt-4">
        <summary className="min-h-8 cursor-pointer font-semibold text-teal">
          What this plan assumes
        </summary>
        <ul className="mt-1 list-disc space-y-1 pl-5 text-muted-foreground">
          {result.assumptions.map((assumption) => (
            <li key={assumption}>{assumption}</li>
          ))}
        </ul>
      </details>
    </Panel>
  );
}

function Figure({
  title,
  value,
  note,
}: {
  title: string;
  value: string;
  note: string;
}) {
  return (
    <div>
      <dt className="font-semibold text-muted-foreground">{title}</dt>
      <dd>
        <span className="block text-2xl font-bold sm:text-3xl">{value}</span>
        <span className="text-sm text-muted-foreground">{note}</span>
      </dd>
    </div>
  );
}

function Fact({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm font-bold text-muted-foreground">{title}</dt>
      <dd>{children}</dd>
    </div>
  );
}
